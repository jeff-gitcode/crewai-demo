# CrewAI SDLC POC Demo Review

Repository: jeff-gitcode/crewai-demo
Date: 2026-12-25
Scope: `demo/` folder + Orca-style SDLC docs
Decision: **Go** for local demo scope (no deployment)

## Scope summary

Reviewed the new standalone Todo API demo and the Orca-style SDLC docs against the POC
evidence on `feature/langfuse-local` (`49174bf`) and `docs/architecture.md`.

## Acceptance criteria verification

| # | Criterion | Result | Evidence |
|---|---|---|---|
| 1 | Demo app/test/config/README exist | PASS | `demo/app/{main,models,store}.py`, `demo/tests/`, `demo/pyproject.toml`, `demo/README.md` |
| 2 | Demo tests pass | PASS | `uv run --with pytest --with httpx pytest -q` → 21 passed |
| 3 | Demo Ruff clean | PASS | `uv run --with ruff ruff check .` → All checks passed |
| 4 | Demo serves contract | PASS | Tests cover `/health`, CRUD, 404, 422, startup failure |
| 5 | Orca-style docs exist | PASS | `docs/{discovery,specs,plans,sdlc,demo}/crewai-sdlc-poc-*` |
| 6 | Evidence vs assumptions separated | PASS | Discovery doc has Evidence/Technical debt/Unknowns; target spec has Assumptions/Open decisions |
| 7 | No POC source changes / no commits | PASS | Working tree only; no commit/deploy performed |

## Findings

No blocking findings.

| Severity | Finding | Disposition |
|---|---|---|
| minor | Demo adds `/health`, `X-Request-ID` logging, and explicit blank-title rejection not present in the POC deterministic fallback | Documented in `demo/README.md`, current-state spec, and demo guide |
| minor | CodeGraph CLI unavailable under WSL; GitNexus used as fallback | Documented as evidence limitation in discovery doc |
| minor | POC code remains in git-ignored worktree on `feature/langfuse-local`; PR #29 open | Recorded as open decision; out of scope for this change |
| minor | Demo is in-memory only (no persistence/auth), matching POC fallback | Documented limitation |

## Verification evidence

- Demo tests: 21 passed; Ruff: All checks passed.
- Graph evidence: POC worktree 1,260 nodes / 2,575 edges / 62 clusters / 83 flows; workspace
  root 4,715 nodes / 7,509 edges / 107 clusters / 266 flows.
- Git history: `49174bf` head of `feature/langfuse-local`; PR #29 OPEN; PR #28 OPEN;
  PR #26 CLOSED.
- POC execution report (unchanged): 205 passed, 1 skipped, 4 E2E deselected; real LLM E2E
  passed in 430.51 s; Docker validation 198 passed, 1 skipped (earlier closeout); API smoke
  10/10; credential hygiene verified.
- Orca reference workspace inspected: `todo-priority-demo` (`app/{main,models,store}.py`,
  tests, `docs/{discovery,specs,plans,sdlc}`) and `driftfish` (`docs/demo.md`).

## Security and credential review

- No credentials, tokens, or `.env` values were added.
- Demo makes no network/LLM calls.
- No cloud/infrastructure mutation or deployment.
- Generated files are UTF-8 and confined to `demo/` and `docs/`.

## Residual risks

- Demo may drift from POC fallback if contracts change; mitigation: docs link + future
  wrapper option.
- Docs reference the POC branch/worktree; if PR #29 is merged or branch deleted, links need
  updating.
- Live LLM E2E was not re-run for this docs/demo-only change (not required; no POC changes).

## Recommendation

Accept the local demo and docs. Commit/PR only after explicit user approval. Revisit open
decisions (wrapper vs standalone, CI, POC merge, Orca feature port) separately.
