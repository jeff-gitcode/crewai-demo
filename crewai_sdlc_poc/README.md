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

## Approval

Architecture and final approval commands will be documented by later tasks:

```text
--approve-architecture
--approve-final
--reject
```

LLM-free and mocked workflows must not represent real agent or test results.

## API

Later tasks will generate the FastAPI Todo API in `generated_todo_app/`. The expected
OpenAPI and documentation endpoints will be:

```text
/openapi.json
/docs
```
