import asyncio

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import update

from pilot.api import create_app
from pilot.board import BoardIn, ContributeIn, boards, create_board, initialize
from pilot.capabilities import lesson_result
from pilot.chapter import SPEC
from pilot.core import compare
from pilot.corpus import PilotError
from pilot.delegation import (ChildOut, GrantIn, TOOLS, TutorIn, run_tutor, specialist_app)
from pilot.lab_contracts import Operation, verify_result
from pilot.network_math import subnet
from pilot.selection import evaluate
from pilot.store import Store
from pilot.team_client import verify_team


class Tools:
    def __init__(self, store):
        self.store, self.calls, self.corrupt = store, 0, False
    async def call(self, name, arguments):
        self.calls += 1
        value = ({"status": "completed", "result": subnet(arguments["cidr"])} if name == "calculate_ipv4"
                 else lesson_result(self.store, arguments["document_id"], name == "list_practice"))
        if self.corrupt:
            if name == "calculate_ipv4":
                value["result"]["usable_hosts"] += 1
            else:
                value["text"] += " forged"
        return value
    async def respond(self, role, grant):
        if grant.operation.name != TOOLS[role]:
            raise PilotError("DELEGATED_SCOPE_DENIED")
        reply = await self.call(grant.operation.name, grant.operation.arguments)
        return ChildOut(role=role, operation=grant.operation,
                        result=verify_result(self.store, grant.operation, reply))
    async def run(self, request):
        return await run_tutor(self.store, self, self, request)


@pytest.fixture
def lab(tmp_path):
    store = Store("sqlite:///" + str(tmp_path / "fifth.sqlite"))
    store.seed(); initialize(store)
    tools = Tools(store)
    async def local(request):
        return await compare(**request.model_dump())
    with TestClient(create_app(store, local, tools)) as client:
        yield client, tools, store
    store.engine.dispose()


def test_learning_identity_and_seven_questions(lab):
    client, _, _ = lab
    assert client.get("/chapter").json()["number"] == SPEC.number
    content = client.get("/knowledge").json()
    assert len(content["questions"]) == 7 and "correct" not in content["questions"][0]
    assert content["sections"][-1]["id"] == "understanding"
    assert client.post("/understanding", json={"answers": [
        question.correct for question in SPEC.questions]}).json()["score"] == 7


@pytest.mark.skipif(SPEC.number != 16, reason="Supervisor chapter")
def test_supervisor_admission_scope_partial_and_wrong_task_output(lab):
    client, tools, store = lab
    assert client.post("/supervision/run", json={}).json()["status"] == "denied"
    assert client.post("/supervision/run", json={
        "allow_draft_preview": True, "max_calls": 2}).json()["calls"] == 0
    assert tools.calls == 0
    request = TutorIn(allow_draft_preview=True)
    output = asyncio.run(tools.run(request))
    assert output.status == "completed" and output.calls == output.delegations == 3
    with pytest.raises(PilotError, match="SUPERVISOR_OUTPUT_INVALID"):
        verify_team(store, request.model_copy(update={"document_id": "dhcp-and-dns"}), output)
    denied = client.post("/supervision/run", json={
        "allow_draft_preview": True, "fixture": "wrong-scope"}).json()
    assert denied["reason_code"] == "DELEGATED_SCOPE_DENIED" and denied["calls"] == 0
    partial = client.post("/supervision/run", json={
        "allow_draft_preview": True, "fixture": "second-wrong-scope"}).json()
    assert partial["status"] == "failed" and partial["calls"] == 1 and partial["delegations"] == 2
    assert len(partial["results"]) == 1 and "explanation:verified" in partial["events"]
    tools.corrupt = True
    failed = client.post("/supervision/run", json={"allow_draft_preview": True}).json()
    assert failed["status"] == "failed" and not failed["results"]
    assert client.post("/supervision/run", json={"max_calls": True}).status_code == 422


@pytest.mark.skipif(SPEC.number != 16, reason="Independent child enforcement")
def test_child_capability_tool_resource_and_output_contract(lab):
    _, tools, store = lab
    grant = GrantIn(operation=Operation(name="read_lesson", arguments={
        "document_id": "network-access-vlans"}), allowed_tool="read_lesson",
        resource="network-access-vlans", allow_draft_preview=True)
    headers = {"Authorization": "Bearer " + "x"*40}
    with TestClient(specialist_app("explanation", store, tools, "x"*40)) as child:
        assert child.post("/respond", json=grant.model_dump()).status_code == 401
        assert child.post("/respond", json=grant.model_dump(), headers={
            "Authorization": "Bearer wrong"}).status_code == 403
        for extra in ({"allowed_tool": "calculate_ipv4"}, {"resource": "dhcp-and-dns"},
                      {"max_calls": 0}, {"allow_draft_preview": False}):
            assert child.post("/respond", json={**grant.model_dump(), **extra},
                              headers=headers).status_code == 403
        assert tools.calls == 0
        assert child.post("/respond", json=grant.model_dump(), headers=headers).status_code == 200
        tools.corrupt = True
        assert child.post("/respond", json=grant.model_dump(), headers=headers).status_code == 503


@pytest.mark.skipif(SPEC.number != 17, reason="Shared board")
def test_board_scope_revision_provenance_and_role_fields(lab):
    client, _, _ = lab
    assert client.post("/boards", json={}).status_code == 403
    board = client.post("/boards", json={"allow_draft_preview": True}).json()
    other = client.post("/boards", json={"allow_draft_preview": True}).json()
    headers = {"Authorization": "Bearer " + board["token"]}
    path = "/boards/" + board["id"]
    assert client.get(path).status_code == 401
    assert client.get("/boards/"+other["id"], headers=headers).status_code == 403
    for role, revision in (("explanation", 0), ("practice", 1)):
        response = client.post(path+"/contributions", json={
            "role": role, "expected_revision": revision}, headers=headers)
        assert response.status_code == 200, response.text
        value = response.json()
        assert value["revision"] == revision + 1
        assert value["contributions"][role]["evidence"]["source_sha256"]
        assert "token" not in value
    assert client.post(path+"/contributions", json={
        "role": "explanation", "expected_revision": 0}, headers=headers).status_code == 409
    assert client.post(path+"/contributions", json={
        "role": "calculation", "expected_revision": 2}, headers=headers).status_code == 422
    assert client.post(path+"/contributions", json={
        "role": "practice", "expected_revision": 2, "text": "override"},
        headers=headers).status_code == 422


@pytest.mark.skipif(SPEC.number != 17, reason="Durable evidence board")
def test_board_invalid_evidence_never_commits_and_stored_corruption_fails(lab):
    client, tools, store = lab
    value = create_board(store, BoardIn(allow_draft_preview=True))
    path = "/boards/" + str(value.id)
    headers = {"Authorization": "Bearer " + value.token}
    tools.corrupt = True
    assert client.post(path+"/contributions", json={
        "role": "explanation", "expected_revision": 0}, headers=headers).status_code == 503
    assert client.get(path, headers=headers).json()["revision"] == 0
    with store.engine.begin() as connection:
        connection.execute(update(boards).where(boards.c.id == str(value.id)).values(
            record={"misconception": value.misconception, "corpus_sha256": value.corpus_sha256,
                    "contributions": {"unauthorized": {}}}))
    assert client.get(path, headers=headers).status_code == 503


@pytest.mark.skipif(SPEC.number != 18, reason="Pattern comparison")
def test_equal_contract_cases_accounting_and_simplest_selection(lab):
    _, tools, store = lab
    value = asyncio.run(evaluate(store, tools, tools, tools))
    assert len(value["rows"]) == 24 and all(row["passed"] for row in value["rows"])
    assert value["selected"] == "workflow" and len(value["eligible"]) == 3
    for row in value["rows"]:
        assert row["output"]["calls"] <= row["request"]["max_calls"]
        assert row["elapsed_ms"] >= 0 and row["provider_cost_usd"] == row["model_tokens"] == 0
    for name in {row["case"] for row in value["rows"]}:
        rows = [row for row in value["rows"] if row["case"] == name]
        assert rows[0]["request"] == rows[1]["request"] == rows[2]["request"]
        assert rows[0]["output"]["results"] == rows[1]["output"]["results"] == rows[2]["output"]["results"]


@pytest.mark.skipif(SPEC.number != 18, reason="No eligible candidate")
def test_failures_are_retained_and_no_selection_is_explicit(lab):
    _, tools, store = lab
    tools.corrupt = True
    value = asyncio.run(evaluate(store, tools, tools, tools))
    assert len(value["rows"]) == 24 and value["selected"] is None and not value["eligible"]
    assert any(not row["passed"] for row in value["rows"])
    assert any(row["passed"] for row in value["rows"])
