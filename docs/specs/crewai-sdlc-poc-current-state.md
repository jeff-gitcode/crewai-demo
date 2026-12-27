# CrewAI SDLC POC Current State

Repository: jeff-gitcode/crewai-demo
Branch base: `master` @ `37604f7` (workspace root), POC worktree `feature/langfuse-local` @ `49174bf`
Date: 2026-12-25

## Purpose

`crewai-sdlc-poc` is a Flow-first, deterministic-orchestration POC that turns one objective
into a validated FastAPI Todo REST API through five CrewAI agents, real tool validation,
bounded repair, review, and two human approval gates.

## Location and packaging

- Runnable POC: `.worktrees/crewai-sdlc-poc/crewai_sdlc_poc` on branch `feature/langfuse-local`
  (ignored by `master`).
- Package: `crewai-sdlc-poc` `0.1.0`, Python `>=3.10`, setuptools `src/` layout.
- Main dependencies: `crewai==1.15.54`, `pydantic>=2,<3`, `fastapi`, `python-dotenv`,
  `langfuse>=4,<5`, `openinference-instrumentation-crewai`, `opentelemetry-sdk`,
  `opentelemetry-exporter-otlp-proto-http`.
- Dev dependencies: `pytest`, `pytest-asyncio`, `httpx`, `ruff`.
- Validation image: `Dockerfile.validation` → `crewai-sdlc-validation:local` (Python 3.13,
  git, FastAPI, httpx, pytest, ruff, uvicorn, CrewAI, tracing deps, `PYTHONPATH=/workspace/src`).

## Components today

| Component | Module | Current behavior |
|---|---|---|
| CLI | `cli.py` | `start`, `resume`, `status`, `approve`, `reject`, `approve-architecture`, `approve-final`, `reject-architecture`, `reject-final`, `test-report`; JSON report on stdout; exit `0/1/2` |
| Flow | `flows/sdlc_flow.py` | `SDLCFlow` listeners/routers: requirements → architecture → gate → implementation → QA → remediation → final gate → completion; fixed readiness probe; state guard |
| State | `state.py` | `WorkflowState` Pydantic model with validated transitions; stages, statuses, approvals, retries, artifacts |
| Persistence | `storage.py` | Atomic JSON save/load under `.sdlc-runs/<workflow-id>/workflow.json`; resumable-state discovery |
| Agents | `agents.py` | Five roles, delegation disabled, optional shared LLM |
| Tasks | `tasks.py` | Six tasks with `output_pydantic` models and explicit input placeholders |
| Crews | `crews/sdlc_crews.py` | `StageRunner` protocol + `CrewStageRunner`; rebuilds crews/tasks per kickoff; `StageOutputError` on missing structured output |
| Tools | `tools/` | File confinement, command allowlist, Docker-first sandbox + host opt-in secret scrubbing, validated approvals/rejections |
| Policies | `policies/` | Repair budget `MAX_REPAIR_ATTEMPTS=3`; blocking findings = critical/blocking/blocker; evidence formatting |
| Tracing | `tracing.py`, `smoke_tracing.py` | Optional Langfuse config/initialization/CrewAI instrumentation; provider-free smoke trace |
| LLM factory | `llm.py` | Optional OpenCode Console Go LLM (`OPENCODE_API_KEY`, `MODEL`, default `deepseek-v4.1-flash`) |
| Reporting | `reporting.py` | Command execution evidence, test-report generation, CLI evidence append (refuses corrupt files) |
| Generated fallback app | `generated_todo_app/` | Deterministic Todo FastAPI app used when no provider credentials/LLM factory |

## Workflow behavior today

1. `start --objective` creates a workflow and runs requirements (auto-approved) then
   architecture/design; it pauses at `waiting_architecture_approval`.
2. `approve --kind architecture --action APPROVE` records the gate; `resume` runs
   implementation → QA → remediation (validation + review/repair) and pauses at
   `waiting_final_approval`.
3. `approve --kind final --action APPROVE`; `resume` checks `completion_gaps` and completes.
4. Rejection preserves feedback in `error_details`, requeues the workflow for revision, and
   never advances/completes the workflow.
5. Validation runs `python -m compileall -q .`, `ruff check --extend-ignore EXE002 .`,
   `pytest -q`, and `pytest -q test_readiness.py` in `app/`. Exit codes 125/126/127 are
   `TOOL_FAILURE` (no repair); other failures are repairable up to 3 attempts; exhaustion is
   `HUMAN_INTERVENTION_REQUIRED`.

## API surface today — deterministic Todo fallback (and new demo parity)

| Method | Path | Request | Response |
|---|---|---|---|
| `GET` | `/todos` | — | Todo list |
| `POST` | `/todos` | `{title, completed?}` | `201` + Todo |
| `GET` | `/todos/{id}` | — | Todo or `404` |
| `PUT` | `/todos/{id}` | `{title, completed?}` | Todo or `404` |
| `DELETE` | `/todos/{id}` | — | `204` or `404` |

Todo: `{"id": 1, "title": "...", "completed": false}`; `title` 1–200 chars;
`completed` boolean default false; unknown fields rejected (`extra="forbid"`).

## Demo surface today (before this change)

- No committed `demo/` folder at the repo root.
- The POC's deterministic app exists only inside the ignored worktree
  (`crewai_sdlc_poc/src/crewai_sdlc_poc/generated_todo_app/`) and is booted by the Node E2E
  config at port `18080`.
- Root docs contain methodology/architecture docs (`docs/architecture.md`,
  `docs/crewai-poc.md`, plans, experience) but no Orca-style `discovery/`, `specs/`, `plans/`,
  `sdlc/`, or `demo/` folders.

## Non-functional constraints

- Human approval gates cannot be bypassed; all state persisted atomically.
- Commands are allowlisted (`python -m compileall|pytest|ruff`, `pytest`, `ruff check|format`,
  `uvicorn`, `git status|--version|diff`); Docker sandbox uses `--network none`, CPU/memory/pids
  limits, bind-mounted workspace, no env passthrough.
- Host execution is blocked unless `ALLOW_HOST_SANDBOX_TESTS=true`; secret-looking env names
  are scrubbed by explicit set + regex.
- Langfuse tracing is optional and non-functional; flush failures are logged only.
- No provider credential is needed for deterministic unit/E2E tests.

## Test baseline today

- Unit/flow: 162 test functions across `crewai_sdlc_poc/tests/*.py`.
- Host suite evidence (2026-12-25): 205 passed, 1 skipped, 4 E2E deselected.
- Subprocess E2E: 4 journeys (`pytest -m e2e`), deterministic fake agents + real validation.
- Live LLM E2E: `tests/crewai-sdlc-journey.e2e.ts` passed on 2026-12-25 (430.51 s, workflow
  `completed`, generated pytest 13 passed, Ruff clean, readiness passed, review non-blocking).
- Demo suite added in this change: 21 tests passed, Ruff clean.

## Technical debt

- POC is not merged to `master`; lives in ignored worktree on `feature/langfuse-local`.
- In-memory Todo storage: no persistence, pagination, auth, or migration story.
- Fallback Todo API accepts whitespace-only titles (`min_length=1` only); demo adds explicit
  blank rejection as documented improvement.
- Worktree and legacy index metadata use Windows paths, breaking native git commands under WSL.
- CodeGraph CLI unavailable under WSL; GitNexus fallback used.
- Live LLM spans for agents/tasks/tools are not verified live; smoke is provider-free.
- `test-report` and CLI evidence are local files only; no CI workflow in current root.

## Risks

- Deployment/infrastructure path is out of scope; no cloud, no image publishing.
- Validation depends on the Docker validation image or explicit host opt-in.
- LLM output quality is not deterministic; repair budget may be exhausted and escalate.

## Unknowns

- Whether `demo/` should eventually host the full CrewAI POC or remain a lightweight app.
- Whether to port Orca `todo-priority-demo` features (priority, PATCH, filtering).
- Whether to merge `feature/langfuse-local` to `master` and/or close PR #29.
