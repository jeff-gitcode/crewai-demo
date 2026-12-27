# CrewAI SDLC POC Target State — Demo Folder and Orca-Style Docs

Repository: jeff-gitcode/crewai-demo
Date: 2026-12-25
Status: Proposed/implemented in working tree

## Summary

Add a committed, runnable `demo/` folder that demonstrates the POC's Todo API contract
without requiring an LLM credential, and add Orca-style SDLC documentation under root
`docs/` (`discovery/`, `specs/`, `plans/`, `sdlc/`, `demo/`) mirroring the structure used by
the Orca demo workspaces (`todo-priority-demo`, `driftfish`).

## Business flow

```text
Operator reads demo guide / architecture doc
  -> runs demo app + tests locally, or runs the POC CLI on branch feature/langfuse-local
  -> reviews SDLC docs (discovery -> specs -> gap -> plan -> checkpoint -> review)
  -> decides whether to promote/merge the POC or extend the demo
```

## Components

| Component | Path | Target behavior |
|---|---|---|
| Runnable demo app | `demo/app/main.py` | FastAPI app factory + module `app`; `/health`, Todo CRUD; `PUT` full update; 404/422 semantics; `X-Request-ID` + JSON request log |
| Demo models | `demo/app/models.py` | Strict `title` 1–200, blank rejection, `StrictBool`, `extra="forbid"`, frozen `Todo` |
| Demo store | `demo/app/store.py` | Thread-safe in-memory `TodoStore` with `reset`, `list`, `get`, `create`, `update`, `delete` |
| Demo tests | `demo/tests/test_api.py`, `test_store.py` | HTTP contract/validation/startup failure + store unit/concurrency tests |
| Demo config | `demo/pyproject.toml` | FastAPI/Pydantic/uvicorn deps; pytest `pythonpath=["."]`; Ruff config |
| Demo guide | `demo/README.md` | Quickstart, API table, curl walkthrough, layout, links to POC docs |
| Discovery doc | `docs/discovery/crewai-sdlc-poc-discovery.md` | Entry points, call chain, dependencies, data flow, tests, technical debt, unknowns |
| Current-state spec | `docs/specs/crewai-sdlc-poc-current-state.md` | What exists today in POC + demo surface |
| Target-state spec | `docs/specs/crewai-sdlc-poc-target-state.md` | This document |
| Gap analysis | `docs/specs/crewai-sdlc-poc-gap-analysis.md` | Current vs target gaps and migration steps |
| Implementation plan | `docs/plans/crewai-sdlc-poc-implementation-plan.md` | Ordered phases, files, verification, rollback |
| Checkpoint | `docs/sdlc/crewai-sdlc-poc-checkpoint.md` | Stage status, artifacts, deferred decisions |
| Review | `docs/sdlc/crewai-sdlc-poc-review.md` | Verification evidence and review decision |
| Demo guide doc | `docs/demo/crewai-sdlc-poc-demo.md` | Demo story, walkthrough, outcomes |

## Functional requirements

1. `demo/` must be runnable with `uv run uvicorn app.main:app` and with `uvicorn app.main:app`
   after installing FastAPI/Pydantic/uvicorn.
2. Endpoints: `GET /health`, `GET /todos`, `POST /todos` (201), `GET /todos/{id}` (404),
   `PUT /todos/{id}` (404), `DELETE /todos/{id}` (204/404).
3. Invalid payloads (blank title, wrong types, unknown fields) return 422.
4. Unknown ids return `404 {"detail": "Todo not found"}`.
5. Responses carry `X-Request-ID`; each request emits one JSON log line.
6. `TODO_API_STARTUP_FAILURE` causes startup to raise `RuntimeError` (matches POC fallback).
7. Tests run locally without LLM credentials: 21 passing.
8. Docs follow Orca-style structure and cite repository evidence and limitations.

## Non-functional requirements

- Python `>=3.10`; no new runtime dependency beyond FastAPI/Pydantic/uvicorn.
- No credentials, network calls, or LLM required for demo or tests.
- Play/pause safety: demo is standalone and does not modify the POC worktree or its ports.
- Deterministic behavior; in-memory storage resets on restart.
- All docs use repo-relative links and state evidence/inference.

## Acceptance criteria

1. `demo/app/{main,models,store}.py`, `demo/tests/*`, `demo/pyproject.toml`, `demo/README.md`
   exist and are committed to the working tree.
2. `cd demo && uv run --with pytest --with httpx pytest -q` passes.
3. `cd demo && uv run --with ruff ruff check .` is clean.
4. Demo app serves `/health`, CRUD, 404, 422 per contract.
5. Orca-style docs exist under `docs/discovery`, `docs/specs`, `docs/plans`, `docs/sdlc`,
   `docs/demo` and link to `docs/architecture.md` and the POC branch.
6. Gap analysis and implementation plan distinguish evidence from assumptions and list
   open decisions.
7. No POC source code is modified; no commits/deployments are made without approval.

## Non-goals

- No change to POC agents, flow, policy, or LLM provider code.
- No merge of `feature/langfuse-local` to `master`.
- No cloud deployment, infrastructure mutation, or image publishing.
- No GitHub issue/Kanban creation.
- No port of Orca `todo-priority-demo` priority/PATCH/filtering features.
- No replacement of the POC's full package with `demo/`.

## Assumptions and open decisions

- Assumption: "similar to orca" means the Orca demo workspace structure
  (`app/{main,models,store}.py`, `tests/`, `docs/` with discovery/specs/plans/sdlc), not the
  Orca CLI/workspace management itself.
- Assumption: the committed demo should mirror the POC's deterministic Todo fallback contract.
- Open decision: whether to merge the POC branch and let `demo/` become a thin launcher over
  `generated_todo_app` instead of a standalone copy.
- Open decision: whether to add a CI workflow for the demo.
