"""Actual deployed native-MCP delegation, PostgreSQL CAS and pattern comparisons."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import json
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
chapter = json.loads((ROOT / "chapter.json").read_text())
base = f"http://127.0.0.1:{chapter['port']}/api"


def api(path, body=None, token=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    with urlopen(Request(base + path, headers=headers,
                         data=json.dumps(body).encode() if body is not None else None),
                 timeout=100) as response:
        return json.load(response)


def denied(path, status, body=None, token=None):
    try:
        api(path, body, token)
    except HTTPError as exc:
        assert exc.code == status, (exc.code, exc.read())
    else:
        raise AssertionError("Expected HTTP rejection")


checks, artifacts = [], {}
if chapter["number"] == 16:
    for goal, calls in (("explanation", 1), ("practice", 1), ("calculation", 1), ("pack", 3)):
        value = api("/supervision/run", {"goal": goal, "allow_draft_preview": True})
        assert value["status"] == "completed" and value["calls"] == value["delegations"] == calls, value
    for extra, code in (({}, "DRAFT_PREVIEW_APPROVAL_REQUIRED"),
                        ({"allow_draft_preview": True, "max_calls": 0}, "CALL_BUDGET_EXHAUSTED"),
                        ({"allow_draft_preview": True, "cidr": "192.0.2.1/33"}, "INVALID_TASK_ARGUMENTS")):
        value = api("/supervision/run", extra)
        assert value["reason_code"] == code and value["delegations"] == value["calls"] == 0, value
    value = api("/supervision/run", {"allow_draft_preview": True, "fixture": "wrong-scope"})
    assert value["reason_code"] == "DELEGATED_SCOPE_DENIED" and value["calls"] == 0 and value["delegations"] == 1, value
    partial = api("/supervision/run", {"allow_draft_preview": True, "fixture": "second-wrong-scope"})
    assert partial["status"] == "failed" and partial["reason_code"] == "DELEGATED_SCOPE_DENIED", partial
    assert partial["calls"] == 1 and partial["delegations"] == 2 and len(partial["results"]) == 1
    assert "explanation:verified" in partial["events"] and "explanation:failed" in partial["events"]
    checks = ["all four retained goals traverse actual supervisor/child containers and native MCP",
              "invalid/unapproved/over-budget tasks deny before delegation",
              "actual child scope denials retain an earlier verified result when the second delegation fails"]
    artifacts = {"partial": partial}
elif chapter["number"] == 17:
    value = api("/boards", {"allow_draft_preview": True})
    path, token = "/boards/" + value["id"], value["token"]
    denied(path, 401)
    other = api("/boards", {"allow_draft_preview": True})
    denied("/boards/"+other["id"], 403, token=token)
    def submit(role):
        try:
            return 200, api(path+"/contributions", {"role": role, "expected_revision": 0}, token)
        except HTTPError as exc:
            return exc.code, json.load(exc)
    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(submit, ("explanation", "practice")))
    assert sorted(row[0] for row in outcomes) == [200, 409], outcomes
    current = api(path, token=token)
    assert current["revision"] == 1 and len(current["contributions"]) == 1
    missing = ({"explanation", "practice"} - set(current["contributions"])).pop()
    result = api(path+"/contributions", {"role": missing, "expected_revision": 1}, token)
    assert result["revision"] == 2 and set(result["contributions"]) == {"explanation", "practice"}
    denied(path+"/contributions", 409, {"role": "practice", "expected_revision": 0}, token)
    denied(path+"/contributions", 422, {"role": "calculation", "expected_revision": 2}, token)
    checks = ["actual concurrent HTTP contributions commit exactly once at PostgreSQL revision zero",
              "explicit reload/retry preserves both role-owned source-verified contributions",
              "actual board capabilities reject missing/cross-board access; invalid roles/stale writes reject"]
    artifacts = {"concurrent_statuses": sorted(row[0] for row in outcomes),
                 "retained_board": result}
else:
    value = api("/patterns/compare", {})
    assert value["selected"] == "workflow" and len(value["rows"]) == 24, value
    assert len(value["eligible"]) == 3 and all(row["passed"] for row in value["rows"])
    for row in value["rows"]:
        assert row["output"]["calls"] <= row["request"]["max_calls"]
        assert row["provider_calls"] == row["model_tokens"] == row["provider_cost_usd"] == 0
    for case in {row["case"] for row in value["rows"]}:
        rows = [row for row in value["rows"] if row["case"] == case]
        assert rows[0]["request"] == rows[1]["request"] == rows[2]["request"]
        assert rows[0]["output"]["results"] == rows[1]["output"]["results"] == rows[2]["output"]["results"]
    checks = ["24 actual policy/case rows include native MCP and actual supervisor delegation",
              "same inputs, budgets and exact verified results; adverse rows retained",
              "actual latency/known calls/zero provider usage recorded; simplest eligible ADR selects workflow"]
    artifacts = value
out = ROOT / "docs/evidence"
out.mkdir(parents=True, exist_ok=True)
(out / "chapter-runtime.json").write_text(json.dumps({
    "status": "passed", "chapter": chapter["number"], "checks": checks, "artifacts": artifacts,
    "recorded_at": datetime.now(timezone.utc).isoformat()}, indent=2) + "\n")
print(json.dumps({"status": "passed", "chapter": chapter["number"], "checks": len(checks)}))
