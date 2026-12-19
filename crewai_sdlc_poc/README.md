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

Set `LLM_PROVIDER`, `MODEL`, and only the credential variable for the selected provider.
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

All approval decisions are persisted atomically. Rejection marks the workflow failed;
`resume` continues only when the persisted approval state permits it.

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

Mocked unit and flow tests use fake runners and commands. Their pass status does not
represent real LLM, CrewAI, or external-service execution. Real CrewAI requires
`LLM_PROVIDER`, `MODEL`, and the provider credential in `.env`, and is not claimed
as executed unless a real kickoff command succeeds and is recorded.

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
