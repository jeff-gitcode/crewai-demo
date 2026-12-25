# CrewAI AI-Native SDLC POC

This package provides the Python project foundation for a CrewAI 1.15.54 AI-native
software delivery workflow built with Pydantic 2 and FastAPI.

## Install

```bash
python -m venv .venv
.venv\Scripts\activate
python -m pip install -e crewai_sdlc_poc[dev]
```

## Test

```bash
python -m pytest -v
python -m ruff check crewai_sdlc_poc/src crewai_sdlc_poc/tests
```

## End-to-end tests

The E2E layer drives the CLI in real subprocesses with deterministic fake agents and real
host validation commands. It is opt-in so the default suite stays fast:

```bash
python -m pytest -m e2e -v
```

It requires pytest, Ruff, FastAPI, httpx and uvicorn installed; Docker is not required. Each
journey uses a temporary state root and reports directory, so committed evidence files are not
modified.

## Credentials

Copy the placeholder environment file before running an LLM-backed workflow:

```bash
copy crewai_sdlc_poc\.env.example crewai_sdlc_poc\.env
```

Set `MODEL` and only the credential variable for the selected provider (for example
`OPENAI_API_KEY`). CrewAI reads `MODEL` (also `MODEL_NAME` / `OPENAI_MODEL_NAME`) and
infers the provider from the model name; the default is `gpt-6-luna`, which needs
`OPENAI_API_KEY`. The POC itself does not read `LLM_PROVIDER`.
Do not commit `.env` or real credentials.

## Workflow

The workflow progresses from requirements and architecture through implementation,
validation, review, and human approval. Architecture and final approval are explicit
gates; a missing or rejected approval keeps the workflow from advancing.
`start --objective` creates the workflow and immediately runs the requirements stage;
there is no separate requirements CLI subcommand.

## Approval
Workflow state is persisted under `.sdlc-runs/<workflow-id>/workflow.json`.

```bash
python -m crewai_sdlc_poc.cli status --workflow-id <id>
python -m crewai_sdlc_poc.cli approve --workflow-id <id> --kind architecture --action APPROVE
python -m crewai_sdlc_poc.cli approve --workflow-id <id> --kind final --action APPROVE
python -m crewai_sdlc_poc.cli reject --workflow-id <id> --kind architecture
python -m crewai_sdlc_poc.cli reject --workflow-id <id> --kind final
python -m crewai_sdlc_poc.cli resume --workflow-id <id>
python -m crewai_sdlc_poc.cli approve-architecture --workflow-id <id>
python -m crewai_sdlc_poc.cli approve-final --workflow-id <id>
python -m crewai_sdlc_poc.cli reject-architecture --workflow-id <id>
python -m crewai_sdlc_poc.cli reject-final --workflow-id <id>
```

All approval decisions are persisted atomically. Rejection preserves feedback and
requeues the architecture or review stage for revision; `resume` continues only when
the persisted state permits it.

## Test and execution reports

Run the real local test and lint commands:

```bash
python -m crewai_sdlc_poc.cli test-report
python -m crewai_sdlc_poc.cli test-report --workflow-id <id>
```

The report is written to `crewai_sdlc_poc/reports/test-report.json`. It records real
exit codes, stdout, stderr, duration, and UTC timestamp for pytest, Ruff, and
`compileall`. `test-report` itself does not append to
`crewai_sdlc_poc/reports/cli-command-evidence.json`; that file records only real
invocations of workflow CLI commands.

## Docker validation image

Build the validation image with:

```bash
cd crewai_sdlc_poc
powershell -ExecutionPolicy Bypass -File build-validation-image.ps1
```

Run validation inside the image (PowerShell; use `$PWD` on Windows, `$(pwd)` on Linux):

```powershell
docker run --rm -v "${PWD}:/workspace" -w /workspace crewai-sdlc-validation:local `
  python -m pytest -q --basetemp=.pytest-tmp-docker tests
docker run --rm -v "${PWD}:/workspace" -w /workspace crewai-sdlc-validation:local `
  ruff check --extend-ignore EXE002 src tests
docker run --rm -v "${PWD}:/workspace" -w /workspace crewai-sdlc-validation:local `
  python -m compileall -q src tests
```

`EXE002` is ignored because Windows bind-mounted generated files have no Linux
executable semantics. Set `CREWAI_VALIDATION_DOCKER_IMAGE` to use a different image.

Mocked unit and flow tests use fake runners and commands. Their pass status does not
represent real LLM, CrewAI, or external-service execution. Real CrewAI requires
`MODEL` and the provider credential in `.env`, and is not claimed as executed unless a
real kickoff command succeeds and is recorded.

## Optional real CrewAI verification

This test is skipped unless all live credentials and opt-in are supplied:

```bash
set CREWAI_LIVE_TEST=true
set MODEL=openai/gpt-4o-mini
set OPENAI_API_KEY=...
python -m pytest -q tests/test_live_crewai_optional.py -m live_crewai
```

Do not commit credentials or put them in reports. If credentials are missing, the test
skips and the POC remains BLOCKED for real LLM evidence.

## Verification status and known limitations

See `docs/execution-report.md` for the fresh closeout evidence. Summary: the host suite
(205 passed, 1 skipped, with 4 E2E tests deselected by default), the opt-in E2E suite
(4 passed), the real-LLM E2E journey (1 passed, 7m12s, real CrewAI Flow through completion),
Ruff, `compileall`, and the API smoke check pass. The POC is **complete on real LLM
evidence** from the `live_sdlc` journey.

- Real LLM kickoff has run through the real CrewAI Flow: the `live_sdlc` E2E journey
  completed requirements, architecture approval, implementation, QA tests, validation
  (Ruff clean, generated pytest 13 passed, readiness passed), review (no blocking
  findings), final approval and completion, then CRUD against the generated API. The
  separate opt-in pytest live test still skips without `CREWAI_LIVE_TEST=true`, `MODEL`,
  and a provider credential.
- Docker validation passes when `CREWAI_VALIDATION_DOCKER_IMAGE` points at the image
  built by `build-validation-image.ps1` (default: `crewai-sdlc-validation:local`).
  The bare `python:3.13-slim` sandbox still lacks Ruff/pytest/FastAPI; Docker 125/126/127
  failures are recorded as `TOOL_FAILURE` and bypass repair.
- `ALLOW_HOST_SANDBOX_TESTS=true` only enables host execution when Docker is
  unavailable; it does not override a working Docker daemon.
- `generated_todo_app/` is a deterministic fallback implementation. It is not produced
  by a real agent run.

## API

Task implementation generates the FastAPI Todo API in `generated_todo_app/`. Start
the generated API, then use:

```text
/openapi.json
/docs
```

Generated API setup from the POC root:

```bash
python -m uvicorn crewai_sdlc_poc.generated_todo_app.main:app --app-dir crewai_sdlc_poc/src --reload
curl http://127.0.0.1:8000/openapi.json
```
