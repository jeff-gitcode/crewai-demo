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

Run validation inside the image:

```bash
docker run --rm -v %CD%:/workspace -w /workspace crewai-sdlc-validation:local `
  python -m pytest -q tests
docker run --rm -v %CD%:/workspace -w /workspace crewai-sdlc-validation:local `
  ruff check src tests
docker run --rm -v %CD%:/workspace -w /workspace crewai-sdlc-validation:local `
  python -m compileall -q src tests
```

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

See `docs/execution-report.md` for the Task 9 evidence. Summary: the full pytest suite,
Ruff, `compileall`, the generated API OpenAPI smoke check, and real CrewAI object
construction pass, but the POC is **not marked complete**.

- A real LLM kickoff has not run: no provider credential was available. Structured
  outputs and tool use against a real model are untested.
- The default Docker sandbox image (`python:3.13-slim`) does not include `ruff`,
  `pytest`, or `fastapi` and runs with networking disabled, so Docker-backed lint and
  test validation currently returns exit code 127 (`TOOL_FAILURE`).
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
