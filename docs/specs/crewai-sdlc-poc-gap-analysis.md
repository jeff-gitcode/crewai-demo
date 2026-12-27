# CrewAI SDLC POC Gap Analysis

Repository: jeff-gitcode/crewai-demo
Date: 2026-12-25

## Current state

- Workspace root `master` documents the methodology and architecture, but has no committed
  runnable demo folder.
- The runnable CrewAI SDLC POC lives only in the ignored worktree
  `.worktrees/crewai-sdlc-poc` on `feature/langfuse-local` (PR #29 open).
- Root docs contain `docs/architecture.md`, `docs/crewai-poc.md`, plans and experience notes,
  but no Orca-style `discovery/`, `specs/`, `plans/`, `sdlc/`, or `demo/` folders.
- POC tests and evidence are extensive (205 passed host suite in execution report, live LLM
  E2E passed, deterministic fallback app exists inside the worktree).
- CodeGraph CLI is unavailable under WSL, so exploration used GitNexus + git/gh + source.

## Future state

- A committed `demo/` folder with a runnable FastAPI Todo API, tests, config, and README.
- Orca-style docs under `docs/` describing discovery, current/target state, gaps, plan,
  checkpoint, review, and demo guide.
- Evidence-backed documentation of limitations and open decisions.

## Missing capabilities → gaps

| # | Gap | Current | Target | Impact |
|---|---|---|---|---|
| 1 | Committed runnable demo | None at repo root | `demo/` app + tests + README | Demo cannot be run from `master` without entering ignored worktree |
| 2 | Demo test suite | POC tests only in worktree | `demo/tests/` 21 tests | No standalone verification of fallback contract |
| 3 | Orca-style SDLC docs | Only methodology/architecture docs | `docs/{discovery,specs,plans,sdlc,demo}` | Missing reviewable SDLC record in root |
| 4 | POC discoverability | POC only in ignored worktree/branch | Architecture + discovery + plan link POC and branch | New contributors cannot find implementation |
| 5 | Demo parity documentation | Implicit fallback contract | Explicit endpoint/validation contract table | Risk of drift between demo and POC fallback |
| 6 | Worktree/CodeGraph WSL ergonomics | Windows path pointers; CodeGraph launcher fails | Documented limitation; GitNexus fallback | Local tooling friction, but documented |

## Risks

- **Drift risk:** demo is a standalone copy of fallback behavior; if POC fallback changes,
  demo may diverge. Mitigation: docs link to POC and record contract; future option to import
  `generated_todo_app`.
- **Scope creep:** porting Orca todo-priority features or merging POC not authorized; kept as
  open decisions/non-goals.
- **Overclaiming:** demo adds `/health`, `X-Request-ID`, blank-title rejection not in POC
  fallback; explicitly documented.
- **Evidence gap:** CodeGraph unavailable under WSL and live LLM not re-run in this change;
  stated in docs.

## Migration steps

1. Commit `demo/app/*`, `demo/tests/*`, `demo/pyproject.toml`, `demo/README.md`.
2. Commit `docs/discovery`, `docs/specs`, `docs/plans`, `docs/sdlc`, `docs/demo` docs.
3. Optionally add demo links to `README.md` Documentation table.
4. Verify demo tests + Ruff.
5. Review whether to merge `feature/langfuse-local` (PR #29) and wire demo to
   `generated_todo_app` in a follow-up.

## Open decisions

- Demo as copy vs thin wrapper over POC `generated_todo_app`.
- Whether to add CI workflow for `demo/`.
- Whether to close/merge PR #29 and expose POC on `master`.
- Whether to port Orca `todo-priority-demo` features (priority, PATCH, filtering).

## Required evidence

- `cd demo && uv run --with pytest --with httpx pytest -q` → 21 passed.
- `cd demo && uv run --with ruff ruff check .` → all checks passed.
- Docs links resolve; branch/commit/PR evidence recorded in discovery doc.
- No POC source changes; `git status` shows only new demo/docs plus pre-existing unrelated
  modifications.
