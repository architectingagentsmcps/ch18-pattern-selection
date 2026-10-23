# Chapter 18 — Choose a Pattern From Retained Evidence

Measure workflow, router and supervisor on identical tasks and select the simplest eligible design.

Standalone local repository `ch18-pattern-selection`. Earlier chapters and the shared authoring
folder are not runtime dependencies.

## Docker Compose

```bash
cp .env.example .env
# Set a fresh POSTGRES_PASSWORD and separate random EXPLANATION_TOKEN/PRACTICE_TOKEN.
# Chapters 16/18 additionally require a distinct CALCULATION_TOKEN.
# Generate each independently with: python3 -c 'import secrets; print(secrets.token_urlsafe(40))'
docker compose up --build -d --wait --wait-timeout 240
docker compose ps -a
```

App: <http://127.0.0.1:8297> — **Chapter lab**.
Swagger: <http://127.0.0.1:8297/api/docs>.
Only the UI is published on loopback. Agents, API, native MCP and PostgreSQL
remain on a private project network. The ingest seed is expected to exit zero.
Each actual specialist/supervisor/MCP server has its own module and container.

For existing volumes, reuse the original private environment file:

```bash
docker compose --env-file /absolute/private/ccna-ch18.env up -d
docker compose --env-file /absolute/private/ccna-ch18.env stop
```

Stop retains data. Never replace an existing volume's password, prune another
project, or copy credentials into source/evidence/screenshots.

## Learn and verify

Start with [the workshop and completed ADRs](docs/fifth-workshop.md),
[API contracts](docs/fifth-api.md) and [architecture](docs/fifth-architecture.md).
The UI includes source inspection, OpenAPI-derived endpoint inventory, working
local Swagger, illustrated concept flashcards, patterns, formulas, models,
code explanations, tools, glossary and seven original questions.

```bash
python3 scripts/verify_runtime.py
python3 scripts/verify_chapter.py
docker run --rm -e PYTHONPATH=/app \
  -v "$PWD/tests:/app/tests:ro" \
  -v "$PWD/requirements.txt:/app/requirements.txt:ro" \
  ccna-ch18-python:0.1.0 \
  python -m pytest -q -p no:cacheprovider /app/tests
cd frontend
npm ci
npm run build
CHROME_PATH=/absolute/path/to/chrome npm run test:e2e
```

Reports: `docs/evidence/`. Chapter screenshots: `screenshots/`.
Chapter 17's actual concurrent writes and API restart are separately verified.
Chapter 18's ADR includes every one of its 24 retained policy/case rows.
Generated source is protected by `chapter-source-manifest.json`, not an
adversarial signing system.

## Honest limits

Original partial CCNA **v1.1 author-draft** material; independent review and
full selected-track leaf-objective coverage remain pending. These services use
retained deterministic reference tasks, not autonomous LLM specialists or
real-device writes. Service and board capabilities are local scopes, not
production learner IAM. Board data remains stored; this lab has no production
retention/deletion policy. The UI keeps its board capability in page memory;
reloading loses that UI access, not the server artifact.

Chapter 18 compares a conditional workflow, dispatch-table router and actual
separate supervisor team. Its tiny retained dataset is not held-out pedagogy,
production latency or learner-outcome evidence. Zero provider tokens/cost does
not mean zero infrastructure or human cost.

`PROPOSAL_MODE=deterministic` is the default. `azure` opts into the **shared
comparison proposer only**, using `AZURE_OPENAI_ENDPOINT`,
`AZURE_OPENAI_DEPLOYMENT`, `AZURE_OPENAI_API_KEY` and
`AZURE_OPENAI_API_VERSION`. Errors never silently fall back. No live Azure or
Azure application-deployment proof is implied.

Temporal and LangGraph were actually introduced in earlier standalone chapters;
these simpler bounded labs deliberately do not deploy unused engines.
Production identity, privacy, migrations, operational resilience, independent
learner/device review and publication approvals remain open.

## Repository names and existing Docker data

Repository folders use `chNN-...` names. Run Docker Compose from this repository.
The explicit `name:` in `compose.yaml` intentionally stays unchanged when the
folder is renamed, preserving existing containers, networks and PostgreSQL
volumes. Keep the same private environment file and project name when reusing
data; a different `-p` selects a separate project and its resources.
