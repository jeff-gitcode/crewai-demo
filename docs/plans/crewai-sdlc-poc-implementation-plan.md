# CrewAI SDLC POC Demo and Docs Implementation Plan

Repository: jeff-gitcode/crewai-demo
Date: 2026-12-25
Status: Completed in working tree (not committed)

## Objective

Create a committed, runnable `demo/` folder mirroring the Orca demo workspace layout for
this repo's deterministic Todo API, plus Orca-style SDLC docs under `docs/`.

## Prerequisites and evidence

- POC behavior verified from `.worktrees/crewai-sdlc-poc` on `feature/langfuse-local`
  (`49174bf`) and `docs/architecture.md`.
- GitNexus graph evidence: worktree 1,260 nodes / 62 clusters / 83 flows; root 4,715 nodes /
  107 clusters / 266 flows.
- Orca demo workspace reference: `/home/jeffl/orca/workspaces/crewai-demo/todo-priority-demo`
  (app/main.py, models.py, store.py, tests, docs).
- CodeGraph CLI unavailable under WSL (documented limitation).

## Ordered phases

### Phase 1 — Discovery and specs (docs first)

- Write `docs/discovery/crewai-sdlc-poc-discovery.md` using the jeff-explore-code-skill
  investigation format.
- Write `docs/specs/crewai-sdlc-poc-current-state.md`,
  `docs/specs/crewai-sdlc-poc-target-state.md`,
  `docs/specs/crewai-sdlc-poc-gap-analysis.md`.
- Acceptance: evidence cited; assumptions/open decisions separated.

### Phase 2 — Demo application scaffold

- Create `demo/pyproject.toml` with FastAPI/Pydantic/uvicorn deps and pytest/ruff config.
- Create `demo/app/models.py` (strict Todo models; blank title rejected; extra forbid;
  frozen Todo).
- Create `demo/app/store.py` (thread-safe in-memory `TodoStore`).
- Create `demo/app/main.py` (app factory, lifespan with `TODO_API_STARTUP_FAILURE`,
  request-ID logging middleware, `/health`, CRUD `/todos` endpoints).
- Acceptance: app imports and serves contract; no credentials/network needed.

### Phase 3 — Demo tests

- Create `demo/tests/test_api.py` (21 total across suites): empty list, create/get, 404s,
  update, delete, invalid payload 422s, health/X-Request-ID, startup failure.
- Create `demo/tests/test_store.py`: create/get/list/update/delete/reset, missing operations,
  concurrent unique ids.
- Acceptance: tests pass deterministically.

### Phase 4 — Demo documentation

- Create `demo/README.md`: quickstart, API table, curl walkthrough, layout, POC relationship.
- Create Orca-style docs: `docs/sdlc/crewai-sdlc-poc-checkpoint.md`,
  `docs/sdlc/crewai-sdlc-poc-review.md`, `docs/demo/crewai-sdlc-poc-demo.md`.
- Optionally link from root README Documentation section.

### Phase 5 — Verification

- `cd demo && uv run --with pytest --with httpx pytest -q` → expect 21 passed.
- `cd demo && uv run --with ruff ruff check .` → expect all checks passed.
- Re-check docs links and git status; confirm no POC source changes.

## Files affected

| Path | Action |
|---|---|
| `demo/app/__init__.py`, `main.py`, `models.py`, `store.py` | create |
| `demo/tests/test_api.py`, `test_store.py` | create |
| `demo/pyproject.toml`, `demo/README.md` | create |
| `docs/discovery/crewai-sdlc-poc-discovery.md` | create |
| `docs/specs/crewai-sdlc-poc-{current-state,target-state,gap-analysis}.md` | create |
| `docs/plans/crewai-sdlc-poc-implementation-plan.md` | create |
| `docs/sdlc/crewai-sdlc-poc-{checkpoint,review}.md` | create |
| `docs/demo/crewai-sdlc-poc-demo.md` | create |
| `README.md` | optional doc link |

## Tests and verification

| Check | Command | Expected |
|---|---|---|
| Demo tests | `cd demo && uv run --with pytest --with httpx pytest -q` | 21 passed |
| Demo lint | `cd demo && uv run --with ruff ruff check .` | All checks passed |
| Demo import | `cd demo && uv run python -c "from app.main import app; print(app.title)"` | app title printed |
| Docs links | manual/link check of relative paths | all resolve |
| POC untouched | `git status` / diff review | no POC source changes |

## Rollout and rollback

- Rollout: add files to `master` working tree and commit after review; no deployment.
- Rollback: delete `demo/` and the new `docs/{discovery,specs,plans,sdlc,demo}` files;
  no existing code or configuration is modified.

## Observability and security

- Demo logs JSON request lines with request IDs; `/health` for local readiness.
- No secrets, credentials, or network access; demo has no auth (documented limitation).
- No deployment or infrastructure mutation.

## Risks and mitigations

| Risk | Mitigation |
|---|---|
| Demo drifts from POC fallback | Document contract + link; follow-up option to import `generated_todo_app` |
| Blank-title behavior differs from POC fallback | Explicitly documented in demo guide and current-state spec |
| Scope creep into POC branch | No POC changes; merge/PR decisions deferred |
| `uv` requires network on first run | Deps are standard; `pip install` fallback documented |

## Open decisions

- Copy vs wrapper over `generated_todo_app`.
- Add CI workflow for demo.
- Merge PR #29 / promote POC to `master`.
- Port Orca priority/PATCH/filtering features.
