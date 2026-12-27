# CrewAI SDLC Demo — Todo API

A small, runnable FastAPI Todo API that demonstrates the output contract of the
[CrewAI AI-Native SDLC POC](../docs/architecture.md): the POC generates and validates a
Todo REST API, and this folder provides a deterministic, standalone version you can run
and test without an LLM credential.

The layout mirrors the Orca demo workspace (`app/main.py`, `app/models.py`,
`app/store.py`, `tests/`, `docs/`), while the endpoint contract mirrors the POC's
`generated_todo_app` fallback.

## Quick start

```bash
cd demo
uv run uvicorn app.main:app --host 127.0.0.1 --port 18080
```

Alternatively with an existing virtualenv:

```bash
python -m pip install fastapi pydantic uvicorn
uvicorn app.main:app --host 127.0.0.1 --port 18080
```

OpenAPI docs: <http://127.0.0.1:18080/docs>

### Run the tests

```bash
cd demo
uv run --with pytest --with httpx pytest -q
```

With an existing virtualenv:

```bash
python -m pip install fastapi pydantic httpx pytest
python -m pytest -q
```

## API

| Method | Path | Request | Response |
|---|---|---|---|
| `GET` | `/health` | — | `{"status": "ok"}` |
| `GET` | `/todos` | — | Todo list |
| `POST` | `/todos` | `{title, completed?}` | `201` + Todo |
| `GET` | `/todos/{id}` | — | Todo or `404` |
| `PUT` | `/todos/{id}` | `{title, completed?}` | Todo or `404` |
| `DELETE` | `/todos/{id}` | — | `204` or `404` |

Todo shape:

```json
{"id": 1, "title": "Write tests", "completed": false}
```

- `title` — strict string, 1–200 characters, blank/whitespace-only rejected.
- `completed` — strict boolean, defaults to `false`.
- Unknown fields are rejected (`extra="forbid"`).
- Unknown ids return `404 {"detail": "Todo not found"}`.
- Invalid payloads return `422`.
- Every response carries `X-Request-ID` and emits one JSON log line per request.
- Storage is an in-memory `dict[int, Todo]` behind a `Lock`; restarting clears it.

## Curl walkthrough

```bash
curl -s http://127.0.0.1:18080/health
curl -s http://127.0.0.1:18080/todos
curl -s -X POST http://127.0.0.1:18080/todos \
  -H 'content-type: application/json' \
  -d '{"title":"Write tests","completed":false}'
curl -s http://127.0.0.1:18080/todos/1
curl -s -X PUT http://127.0.0.1:18080/todos/1 \
  -H 'content-type: application/json' \
  -d '{"title":"Draft and review","completed":true}'
curl -s -i -X DELETE http://127.0.0.1:18080/todos/1
```

## Repository layout

| Path | Purpose |
|---|---|
| `app/main.py` | FastAPI app factory, middleware, health and CRUD routes |
| `app/models.py` | `TodoCreate`, `TodoUpdate`, `Todo` Pydantic models |
| `app/store.py` | Thread-safe in-memory `TodoStore` |
| `tests/test_api.py` | HTTP contract and validation tests |
| `tests/test_store.py` | Store behavior and concurrency tests |
| `pyproject.toml` | Demo dependencies and test/lint configuration |

## Relationship to the CrewAI SDLC POC

- The POC lives in the git worktree `.worktrees/crewai-sdlc-poc` on branch
  `feature/langfuse-local` (see [`docs/architecture.md`](../docs/architecture.md)).
- The POC's `generated_todo_app` fallback is the deterministic Todo app used for the
  recorded E2E journey; this demo surfaces the same contract as a reviewable,
  committed app folder.
- POC SDLC docs: [`docs/discovery/crewai-sdlc-poc-discovery.md`](../docs/discovery/crewai-sdlc-poc-discovery.md),
  [`docs/specs/crewai-sdlc-poc-current-state.md`](../docs/specs/crewai-sdlc-poc-current-state.md),
  [`docs/plans/crewai-sdlc-poc-implementation-plan.md`](../docs/plans/crewai-sdlc-poc-implementation-plan.md),
  [`docs/sdlc/crewai-sdlc-poc-checkpoint.md`](../docs/sdlc/crewai-sdlc-poc-checkpoint.md),
  [`docs/demo/crewai-sdlc-poc-demo.md`](../docs/demo/crewai-sdlc-poc-demo.md).
