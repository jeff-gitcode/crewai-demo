# CrewAI SDLC POC Discovery

Feature: CrewAI AI-Native SDLC POC and runnable demo surface
Repository: jeff-gitcode/crewai-demo
Branch base: `master` @ `37604f7` (workspace); POC worktree `feature/langfuse-local` @ `49174bf`
POC location: `.worktrees/crewai-sdlc-poc` (git-ignored in `master`)
Date: 2026-12-25

## Scope

- **Question:** How does the CrewAI AI-Native SDLC POC work end to end, and what should a
  committed `demo/` folder plus Orca-style SDLC documentation contain?
- **Repository state:** Workspace root on `master` (`37604f7`); the runnable POC lives in the
  ignored worktree `.worktrees/crewai-sdlc-poc` on `feature/langfuse-local` (`49174bf`).
- **Evidence availability:**
  - CodeGraph CLI is installed but fails under WSL because its launcher resolves a Windows
    path (`D:\mnt\c\Users\jeffl\AppData\Local\codegraph\...`); GitNexus graph analysis was
    used as the code-intelligence fallback and is stated as a limitation.
  - GitNexus POC worktree index: 1,260 nodes, 2,575 edges, 62 clusters, 83 flows. Workspace
    root index: 4,715 nodes, 7,509 edges, 107 clusters, 266 flows.
  - Git history is available from the main repository refs; GitHub PR metadata is available
    via `gh`.
  - `tests/` and generated/committed evidence files were read directly.

## Entry points

| Entry point | Location | Purpose |
|---|---|---|
| `python -m crewai_sdlc_poc.cli` | `crewai_sdlc_poc/src/crewai_sdlc_poc/cli.py:main` | Operator CLI: `start`, `resume`, `status`, `approve`, `reject`, approval shortcuts, `test-report` |
| `cli.build_parser()` | `cli.py` | Declares the full CLI surface and defaults (`.sdlc-runs`, `crewai_sdlc_poc/reports`) |
| `create_workflow(state_root, objective)` | `flows/sdlc_flow.py` | Creates `.sdlc-runs/<id>/objective.txt` + `workflow.json` |
| `run_workflow(state_root, workflow_id, runner, command_runner)` | `flows/sdlc_flow.py` | Reloads persisted state and kicks off `SDLCFlow` |
| `SDLCFlow` | `flows/sdlc_flow.py:238-573` | CrewAI Flow stage listeners, routers, approval pauses, remediation loop |
| `CrewStageRunner` | `crews/sdlc_crews.py:58-135` | Rebuilds one single-task crew per stage; validates Pydantic stage outputs |
| `run_in_sandbox` | `tools/sandbox_tools.py:165-329` | Docker-first allowlisted validation command execution |
| `uvicorn app.main:app` | `demo/app/main.py` (new committed demo) | Runnable deterministic Todo API demo |

## Call chain

### POC workflow

```text
CLI main()
  -> create_workflow() / load_state()
  -> _execute()
       -> optional Langfuse initialize + trace_cli_kickoff()
       -> run_workflow()
            -> SDLCFlow.kickoff(inputs=persisted state)
                 -> route_entry() -> requirements | architecture | implementation | qa
                                     | remediate | complete | pause | halt
                 -> requirements_stage()
                      -> CrewStageRunner.requirements(objective)
                           -> build_agents() + build_stage_tasks() + Crew.kickoff()
                      -> validate_requirements() -> requirements.md
                      -> advance_stage(architecture)
                 -> architecture_stage()
                      -> CrewStageRunner.design(objective, requirements)
                      -> validate_design() -> design.md
                      -> status = waiting_architecture_approval  (HUMAN GATE 1)
                 -> implementation_stage()
                      -> architecture approval guard
                      -> CrewStageRunner.implementation(...) -> app/*.py
                 -> qa_stage()
                      -> CrewStageRunner.tests(...) -> app/test_*.py
                 -> remediation_stage()
                      -> _validate(): compileall, ruff, pytest, readiness probe
                      -> _repair(evidence) [bounded, max 3] / _review()
                      -> _escalate() or _fail_tool() on unrecoverable failure
                 -> final_gate_stage()
                      -> status = waiting_final_approval           (HUMAN GATE 2)
                 -> completion_stage()
                      -> completion_gaps() -> stage=completed, status=completed
```

### Rejection/resume path

```text
CLI reject/approve(... REJECT)
  -> apply_rejection(state, feedback, final=...)
       -> validates stage + waiting status
       -> decision = rejected; status = running
       -> error_details = {revision_required, gate, feedback}
  -> CLI resume -> run_workflow()
       -> route_entry()
            architecture rejection -> architecture_stage(design input includes feedback)
            final rejection        -> remediation_stage(feedback in evidence/review/repair)
  -> _consume_revision_feedback() only after a revision kickoff uses it
```

### Demo app request path

```text
HTTP request
  -> log_request middleware (X-Request-ID + JSON log line)
  -> route in demo/app/main.py
  -> demo/app/store.py TodoStore method (Lock-guarded in-memory dict)
  -> demo/app/models.py Pydantic model serialization
```

## Key symbols and files

| Symbol / file | Evidence | Role |
|---|---|---|
| `SDLCFlow` | `flows/sdlc_flow.py:238-573`; graph context imported by `cli.py`, `smoke_tracing.py`, `tests/test_cli.py`, `tests/test_flow.py` | Orchestration and state transitions |
| `SDLCFlow.remediation_stage` | `flows/sdlc_flow.py` | Validation → repair → review loop with bounded retries |
| `SDLCFlow._validate` | `flows/sdlc_flow.py` | Four real command checks + `test_results` persistence |
| `CrewStageRunner` | `crews/sdlc_crews.py:58-135` | Stage runner protocol implementation; rebuilds crews per kickoff |
| `StageRunner` | `crews/sdlc_crews.py` | Six-method protocol used by the Flow and tests |
| `AgentRoster` / `build_agents` | `agents.py` | Five roles: Product Owner, Software Architect, Backend Developer, QA Engineer, Code Reviewer |
| `build_stage_tasks` / output models | `tasks.py` | Six tasks and Pydantic schemas (`RequirementsOutput`, `DesignOutput`, `ImplementationOutput`, `GeneratedTestsOutput`, `RepairOutput`, `ReviewOutput`) |
| `WorkflowState` / `WorkflowStatus` / `StageStatus` | `state.py` | Persisted state machine with guarded transitions |
| `save_state` / `load_state` | `storage.py` | Atomic JSON persistence + resume discovery |
| `apply_approval` | `tools/approval_tools.py:70-122`; called by `cli.main` and tests | Validated architecture/final approval and rejection |
| `run_allowlisted_command` | `tools/command_tools.py` | Allowlisted argv validation before sandbox execution |
| `run_in_sandbox` | `tools/sandbox_tools.py:165-329`; called by `run_allowlisted_command` + tools tests | Docker isolation, host opt-in, secret scrubbing |
| `read_text` / `write_text` | `tools/file_tools.py` | Workspace-confined file access |
| `initialize_langfuse` / `trace_kickoff` | `tracing.py` | Optional Langfuse + CrewAI instrumentation |
| `ProviderFreeFlow` / `run_smoke` | `smoke_tracing.py` | Provider-free trace smoke verification |
| `generated_todo_app` | `src/crewai_sdlc_poc/generated_todo_app/{main,fallback}.py` | Deterministic fallback FastAPI Todo API |
| `demo/app/*` | New committed demo in this change | Standalone runnable Todo API mirroring the fallback contract |
| `Dockerfile.validation` | `crewai_sdlc_poc/Dockerfile.validation` | Python 3.13 validation image with FastAPI, pytest, Ruff, uvicorn, CrewAI |

## Dependencies

- Runtime: `crewai==1.15.54`, `pydantic>=2,<3`, `fastapi`, `python-dotenv`,
  `langfuse>=4,<5`, `openinference-instrumentation-crewai`, `opentelemetry-sdk`,
  `opentelemetry-exporter-otlp-proto-http`.
- Dev/test: `pytest`, `pytest-asyncio`, `httpx`, `ruff`.
- POC Python requirement: `>=3.10`; validation image uses Python 3.13.
- Node E2E layer: `e2e`, `@e2e-dev/web`, `@e2e-dev/html-reporter`, Allure, ffmpeg-static,
  AI SDK packages (`package.json`).
- Demo folder: FastAPI + Pydantic + uvicorn; dev `pytest`, `httpx`, `ruff`.

## Data flow

```text
objective string
  -> .sdlc-runs/<workflow-id>/objective.txt (artifact_paths["objective"])
  -> RequirementsOutput -> requirements.md (artifact_paths["requirements"])
  -> DesignOutput       -> design.md       (artifact_paths["design"])
  -> ImplementationOutput.files -> app/<path> (implementation:<path>)
  -> GeneratedTestsOutput.files -> app/<path> (tests:<path>)
  -> validation records -> workflow.json test_results
  -> RepairOutput.files -> overwrite app/<path>
  -> ReviewOutput -> workflow.json review_result
  -> approval decisions -> workflow.json (requirements_approval, architecture_approval, final_approval)
  -> completion -> stdout JSON approval evidence + optional cli-command-evidence.json
```

File writes stay under `.sdlc-runs/<workflow-id>/`; validation commands run with `cwd=app/`
and `workspace_root=app/` through the sandbox.

## Important tests and configuration

- Unit/flow suite: 162 test functions across `crewai_sdlc_poc/tests/*.py` (state 18, flow 27,
  tools 16, validation 12, CLI 10, tracing 37, Todo API 7, agents 7, reporting 5, repair 5,
  rejection/revision 4, live optional 4, validation image 3, crews 3, llm 3, approval evidence 1).
- Subprocess E2E: `crewai_sdlc_poc/tests/e2e/test_workflow_e2e.py` — `pytest -m e2e`; journeys
  cover happy path, architecture rejection revision, process-boundary resume, API smoke via
  uvicorn + httpx.
- Live CrewAI opt-in: `live_crewai` marker requires `CREWAI_LIVE_TEST=true`, `MODEL`, and a
  provider credential.
- Agent-driven E2E: `tests/crewai-sdlc-journey.e2e.ts` + `e2e.config.ts`; `npm run test:e2e:live`
  runs the real CrewAI Flow, generated Todo API CRUD, Swagger UI, video/Allure.
- Recorded evidence: `crewai_sdlc_poc/docs/execution-report.md` (2026-12-25) — real LLM E2E
  passed (430.51 s, workflow `completed`, generated pytest 13 passed, Ruff clean, readiness
  passed, review blocking false); host suite 205 passed, 1 skipped, 4 E2E deselected.
- Orca reference workspace: `/home/jeffl/orca/workspaces/crewai-demo/todo-priority-demo` is a
  separate clone/branch (`demo/todo-priority`) of an older base (`7e9710e`); its README
  baseline is 60 passed and its checkpoint records 74 tests passing after the priority
  change. It is not the current POC.
- Demo folder verification: `cd demo && uv run --with pytest --with httpx pytest -q` →
  21 passed; `uv run --with ruff ruff check .` → all checks passed.

## Architecture summary

The POC is a deterministic CrewAI Flow over five CrewAI agents and single-task sequential
crews. Agents only emit structured Pydantic stage outputs; the Flow owns stage/status
transitions, human approval gates, validation via real subprocesses in a Docker-or-host
sandbox, bounded repair (max 3), review blocking policy, atomic JSON persistence, and
completion invariants. Optional Langfuse tracing wraps the kickoff without affecting
workflow behavior. A deterministic FastAPI Todo API (`generated_todo_app`) is the
known-valid fallback and the target contract demonstrated by the new committed `demo/`
folder.

## Evidence

- **Source:** `crewai_sdlc_poc/src/crewai_sdlc_poc/**` (flow, crews, tasks, agents, state,
  storage, tools, policies, tracing, reporting, generated_todo_app); `crewai_sdlc_poc/tests/**`.
- **Call graph:** GitNexus worktree index — key clusters `Flows` (30 symbols, cohesion 0.913),
  `Crews` (13, 0.900), `Policies` (12, 0.897), `Tools` (12, 0.917), `E2e` (7, 1.000);
  flows include `Main → Flush_langfuse`, `Main → Workflow_dir`, `Main → Kickoff`,
  `Remediation_stage → Workflow_dir`, `Review_decision → _value`.
- **Git history:** `feature/langfuse-local` head `49174bf` (2026-12-25, "docs: capture session
  lessons in AGENTS, skills, and experience"); branch diff vs `master` includes 122 files,
  22,453 insertions (POC package, tests, E2E, docs, plans). Recent commits cover real LLM
  journey, LLM reasoning effort fixes, prompt lint rules, and Langfuse tracing.
- **Pull requests:** `gh pr list --head feature/langfuse-local` → PR #29 OPEN ("test: opt-in
  CLI E2E layer and POC closeout fixes"); `feature/crewai-sdlc-poc` → PR #28 OPEN
  ("feat: add CrewAI AI-native SDLC POC") and PR #26 CLOSED ("feat: add Langfuse CrewAI tracing").
- **Tests:** unit/flow suite, subprocess E2E, live opt-in, agent-driven journey; execution
  report evidence listed above; demo 21 tests passed and Ruff clean.
- **CodeGraph limitation:** CLI failure under WSL: `Cannot find module
  'D:\mnt\c\Users\jeffl\AppData\Local\codegraph\current\lib\dist\bin\codegraph.js'`.
  GitNexus indexes were used instead; this is recorded as an evidence limitation.

## Technical debt

- The POC code is only in the git-ignored worktree `.worktrees/crewai-sdlc-poc` and not
  committed on `master`; the root workspace index therefore cannot see it.
- Worktree `.git` pointers and legacy `.gitnexus` metadata use Windows paths
  (`D:/dev/crewai-demo/...`), making native git worktree commands fail from WSL.
- The generated Todo API is in-memory only (no persistence, pagination, or auth).
- The POC's deterministic fallback accepts whitespace-only titles (only `min_length=1`),
  whereas the new demo rejects blank titles explicitly (documented in the demo guide).
- Langfuse live verification covers a provider-free Flow smoke; agent/task/LLM/tool spans
  have not been verified live.
- No real provider credential is required/used for the deterministic demo; the live LLM
  journey is opt-in and long-running (~7 minutes).

## Risks

- Confusing the Orca workspace clones (`todo-priority-demo`, `driftfish`) with the current
  repo state; they are separate branches/clones.
- Over-claiming demo equivalence with the LLM-generated app; the demo mirrors the fallback
  contract, not arbitrary LLM output.
- Demo adds `/health` and `X-Request-ID` logging not present in the POC fallback; docs call
  this out.
- Validation sandbox default image (`crewai-sdlc-validation:local`) must exist or Docker
  validation fails with `TOOL_FAILURE`; host fallback requires explicit
  `ALLOW_HOST_SANDBOX_TESTS=true`.

## Unknowns

- Whether the user wants the `demo/` folder to be a copy of the full POC package or a
  lightweight app surface; this change chose a lightweight runnable app mirroring the
  POC's generated Todo API contract.
- Whether these docs should live in the root `docs/` tree or a dedicated workspace; they
  were placed under `docs/{discovery,specs,plans,sdlc,demo}/`.
- Whether the Orca `todo-priority-demo` feature set (priority field, PATCH, filtering)
  should be ported; not in scope for this change.
- Whether the POC worktree branch should be merged into `master`; not authorized here.
