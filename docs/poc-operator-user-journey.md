# Building the CrewAI SDLC for the Todo API Demo — User Journey

This document shows how the CrewAI AI-native SDLC POC is built and how to run it, from a
clean checkout to a completed workflow that produces a runnable FastAPI Todo API. It follows
the real code in `crewai_sdlc_poc/src/crewai_sdlc_poc/` and the commands in the README and
execution report.

**Framing:** the orchestration is a deterministic CrewAI `Flow`. Five agents produce
structured stage outputs; the Flow makes every pass/fail decision with deterministic tools.
Human approval gates cannot be bypassed. The CLI, state persistence, validators, Docker
image, and API server are real, and a real LLM kickoff is proven by the recorded
`tests/crewai-sdlc-journey.e2e.ts` journey on `deepseek-v4.1-flash` (2026-12-25). The POC
verdict is **COMPLETE on real LLM E2E evidence** (see `crewai_sdlc_poc/docs/execution-report.md`).

---

## 1. Architecture at a glance

```
Objective ("Build a Todo REST API")
   |
   +-- Flow requirements stage  -> requirements.md
   +-- Flow architecture stage  -> design.md
   +-- HUMAN GATE: architecture approval
   +-- implementation stage     -> app/main.py
   +-- QA stage                 -> app/test_*.py
   +-- validation (compileall, Ruff, pytest, readiness)
   +-- bounded repair (max 3) on real failure evidence
   +-- code review -> blocking findings return to repair
   +-- HUMAN GATE: final approval
   +-- completion -> COMPLETED
```

Four design rules:

1. **Flow-first** — stage transitions, routers, gates, and persistence live in
   `flows/sdlc_flow.py`, not in agent conversations.
2. **Explicit upstream inputs** — each stage receives artifact text through kickoff inputs
   (`{objective}`, `{requirements}`, `{design}`, `{implementation}`, `{tests}`,
   `{failure_evidence}`), never through CrewAI `context`, so stale outputs cannot leak.
3. **Deterministic decisions** — agents propose; tools and policies decide.
4. **Resumable state** — `.sdlc-runs/<workflow-id>/workflow.json` is the source of truth.

---

## 2. Build the AI development team (`agents.py`)

`build_agents()` returns a frozen `AgentRoster` of five `crewai.Agent` objects. Every agent
has a role, a goal, a backstory, `allow_delegation=False`, and an optional `llm` override.

| Agent | Goal | Main output |
|---|---|---|
| Product Owner | Turn the objective into testable requirements and acceptance criteria | `requirements.md` |
| Software Architect | Design REST endpoints, data models, and error handling from approved requirements | `design.md` |
| Backend Developer | Implement the approved design as executable, lint-clean source; repair from evidence | `app/*.py` |
| QA Engineer | Write pytest tests covering every acceptance criterion, including 404/422 | `app/test_*.py` |
| Code Reviewer | Review quality, security, maintainability; classify blocking findings | `review_result` in state |

`CrewStageRunner` (`crews/sdlc_crews.py`) rebuilds tasks and crews on **every** kickoff and
runs one single-task sequential crew per stage. `repair()` uses a developer-only crew. This
is what keeps earlier task output out of later stages.

The stage LLM comes from `llm.py` (`build_llm()`): when `OPENCODE_API_KEY` is set it returns
a CrewAI `LLM` against the OpenCode Console Go OpenAI-compatible endpoint
(`https://opencode.ai/inference/go/openai/v1`) using `MODEL` or the non-reasoning default
`deepseek-v4.1-flash`, `temperature=0`, low reasoning effort, and session headers
(`x-opencode-session: crewai-sdlc-e2e`, `User-Agent: crewai-sdlc-poc/1.0`). Without the key
it returns `None`, so agents use CrewAI's default LLM configuration — not a deterministic
fake. Fake agents exist only in tests, which inject a fake `StageRunner` via `runner_factory`
(`crewai_sdlc_poc/tests/e2e/fakes.py`, `_cli_entry.py`).

---

## 3. Define structured tasks (`tasks.py`)

`build_stage_tasks()` builds six `Task` objects with `output_pydantic` models:

| Task | Input placeholders | Output model |
|---|---|---|
| `requirements` | `{objective}` | `RequirementsOutput(summary, functional_requirements, acceptance_criteria)` |
| `design` | `{requirements}` | `DesignOutput(summary, endpoints, data_models, error_handling)` |
| `implementation` | `{objective}`, `{requirements}`, `{design}` | `ImplementationOutput(summary, files)` |
| `qa` | `{requirements}`, `{design}`, `{implementation}` | `GeneratedTestsOutput(files, covered_acceptance_criteria)` |
| `repair` | `{requirements}`, `{design}`, `{implementation}`, `{failure_evidence}` | `RepairOutput(root_cause, files)` |
| `review` | `{requirements}`, `{design}`, `{implementation}`, `{tests}` | `ReviewOutput(summary, findings)` |

Each `SourceFile` carries a workspace-relative `path` and full `content`. The Flow writes
those files into the workflow's `app/` directory and records each path in
`state.artifact_paths` as `implementation:<path>` or `tests:<path>`.

---

## 4. Orchestrate with the Flow (`flows/sdlc_flow.py`)

`SDLCFlow` extends `crewai.flow.Flow[SDLCFlowState]`. Key listeners and routers:

| Listener | What it does | Router outcome |
|---|---|---|
| `entry` / `route_entry` | Rebuilds the next step from persisted state | `requirements`, `architecture`, `implementation`, `qa`, `remediate`, `complete`, or `pause` |
| `requirements_stage` | Runs Product Owner, validates output, writes `requirements.md` | `architecture` or `halt` |
| `architecture_stage` | Runs Architect, validates `DesignOutput`, writes `design.md`, sets `WAITING_ARCHITECTURE_APPROVAL` | pause |
| `implementation_stage` | Requires approved architecture; writes developer files | `qa` or `halt` |
| `qa_stage` | Writes generated pytest files | `remediate` or `halt` |
| `remediation_stage` | Validates, repairs, reviews in a loop until gates pass | `final_gate` or `halt` |
| `final_gate_stage` | Sets `WAITING_FINAL_APPROVAL` | pause |
| `completion_stage` | Checks all completion conditions, then `COMPLETED` | end |

`_validate()` runs four real commands in the generated `app/` directory:

```
python -m compileall -q .
ruff check --extend-ignore EXE002 .
python -m pytest -q
python -m pytest -q test_readiness.py
```

The readiness probe is fixed orchestrator text: it imports `main:app` and asserts
`GET /openapi.json` returns 200. The LLM never decides success; command exit codes do.

`_review()` runs the reviewer, stores `review_result`, and returns blocking evidence.
`_repair()` calls the developer with the real stderr/failure text and increments
`retry_count`. Rejection feedback is appended to the next architecture design input, the
re-review implementation input, or repair evidence, then consumed.

---

## 5. Persist and guard state (`state.py`, `storage.py`)

`WorkflowState` is a Pydantic model with `validate_assignment=True` and these fields:
`workflow_id`, `stage`, `status`, `requirements_approval`, `architecture_approval`,
`final_approval`, `implementation_status`, `test_results`, `retry_count`, `review_result`,
`error_details`, `artifact_paths`.

- `StageStatus`: `requirements → architecture → implementation → qa → review → completed`.
- `WorkflowStatus`: `pending`, `running`, `waiting_approval`,
  `waiting_architecture_approval`, `waiting_final_approval`, `completed`, `failed`.
- `ApprovalDecision`: `pending`, `approved`, `rejected`.
- `advance_stage()` only allows one adjacent stage forward; `transition_status(COMPLETED)`
  requires the completed stage and final approval.
- `storage.py` writes state atomically to `.sdlc-runs/<id>/workflow.json`. Every CLI command
  loads it from disk, so a fresh process can resume an interrupted workflow.

---

## 6. Tools, isolation, and policies

**Deterministic tools** (`tools/`):
- `file_tools.py` — `read_text`, `write_text` confined to the workflow directory.
- `command_tools.py` — allowlisted command runner.
- `sandbox_tools.py` — `run_in_sandbox` runs commands in Docker (`--network none`, workspace
  bind mount, resource limits, no env passthrough), or on the host only when
  `ALLOW_HOST_SANDBOX_TESTS=true` and Docker is unavailable. Secret-looking env vars are
  scrubbed by pattern before host execution.
- `approval_tools.py` — `apply_rejection` is the single validated rejection path; it
  requeues the gate for revision and preserves feedback.

**Validation image**: `Dockerfile.validation` + `build-validation-image.ps1` build
`crewai-sdlc-validation:local`; `CREWAI_VALIDATION_DOCKER_IMAGE` selects the image. Ruff uses
`--extend-ignore EXE002` because Windows bind mounts have no Linux executable bit. Docker
exit codes 125/126/127 are recorded as `TOOL_FAILURE` and bypass repair.

**Policies**: `retry_policy.py` allows at most 3 repair attempts
(`MAX_REPAIR_ATTEMPTS = 3`); `review_policy.py` treats critical/blocking findings as
blocking. Exhaustion marks `HUMAN_INTERVENTION_REQUIRED`; tool failure marks `TOOL_FAILURE`,
with evidence preserved in `error_details`.

---

## 7. Run the SDLC from a clean checkout

All commands run from the worktree root `D:/dev/crewai-demo/.worktrees/crewai-sdlc-poc`.

### 7.1 Install and configure

```bash
python -m venv .venv
.venv\Scripts\activate
python -m pip install -e "crewai_sdlc_poc[dev]"
copy crewai_sdlc_poc\.env.example crewai_sdlc_poc\.env
```

`build_llm()` reads the process environment: set `OPENCODE_API_KEY` to enable real CrewAI
LLMs, and optionally `MODEL` (default `deepseek-v4.1-flash`). Without `OPENCODE_API_KEY` it
returns `None` and CrewAI uses its default LLM configuration — deterministic fake agents
exist only in tests, which inject a fake `StageRunner`. `.env.example` lists placeholders
for `MODEL`, the Docker validation image, provider keys, and Langfuse; the POC CLI path does
not load `crewai_sdlc_poc/.env` itself (and `OPENCODE_API_KEY` is not in the example file),
so export the variables in the shell that runs the CLI. Never commit real credentials.

Build the validation image (optional but recommended):

```powershell
cd crewai_sdlc_poc
powershell -ExecutionPolicy Bypass -File build-validation-image.ps1
```

### 7.2 Start the workflow and pass the first gate

```bash
python -m crewai_sdlc_poc.cli start --objective "Build a Todo REST API"
```

The command prints approval-evidence JSON. Save its `workflow_id`. State is now at stage
`architecture`, status `waiting_architecture_approval`, with `requirements.md` and
`design.md` on disk.

```bash
python -m crewai_sdlc_poc.cli approve --workflow-id <id> --kind architecture --action APPROVE
python -m crewai_sdlc_poc.cli resume --workflow-id <id>
```

`resume` runs implementation, QA, validation, bounded repair, and review. It ends at stage
`review`, status `waiting_final_approval`.

### 7.3 Reject instead (revision loop)

```bash
python -m crewai_sdlc_poc.cli reject --workflow-id <id> --kind architecture \
  --feedback "Add PUT and DELETE to the design"
python -m crewai_sdlc_poc.cli resume --workflow-id <id>
```

The architecture stage re-runs with your feedback appended to its design input; the flag is
consumed afterwards. A final rejection similarly feeds the re-review and repair steps:

```bash
python -m crewai_sdlc_poc.cli reject --workflow-id <id> --kind final \
  --feedback "Handle duplicate titles"
python -m crewai_sdlc_poc.cli resume --workflow-id <id>
```

### 7.4 Complete the workflow

```bash
python -m crewai_sdlc_poc.cli approve --workflow-id <id> --kind final --action APPROVE
python -m crewai_sdlc_poc.cli resume --workflow-id <id>
```

Completion is only recorded when requirements and architecture are approved, implementation
exists, tests and readiness passed, review is clean, and final approval is present. The
state reaches stage `completed`, status `completed`.

### 7.5 Inspect the result

```bash
python -m crewai_sdlc_poc.cli status --workflow-id <id>
type .sdlc-runs\<id>\workflow.json
```

Key files: `requirements.md`, `design.md`, `app/main.py`, generated `app/test_*.py`, plus
`crewai_sdlc_poc/reports/test-report.json` and `cli-command-evidence.json`.

### 7.6 Run with the real LLM

```powershell
$env:OPENCODE_API_KEY = [Environment]::GetEnvironmentVariable('OPENCODE_API_KEY','User')
# optional: $env:MODEL = 'deepseek-v4.1-flash'
python -m crewai_sdlc_poc.cli start --objective "Build a Todo REST API"
```

The same `approve` / `reject` / `resume` sequence applies. Real runs spend model credits and
take several minutes; the default pytest and `npm run test:e2e` suites never call an LLM.

The recorded automated real-LLM journey uses the E2E runner's `OPENAI_API_KEY` and maps it
to the CLI's `OPENCODE_API_KEY` (`tests/crewai-sdlc-journey.e2e.ts`):

```powershell
$env:OPENAI_API_KEY = [Environment]::GetEnvironmentVariable('OPENCODE_API_KEY','User')
npm run test:e2e:live
```

---

## 8. Run the generated Todo API

```bash
python -m uvicorn crewai_sdlc_poc.generated_todo_app.main:app \
  --app-dir crewai_sdlc_poc/src --host 127.0.0.1 --port 18080
```

Or serve the app produced by the workflow:

```bash
python -m uvicorn main:app --app-dir .sdlc-runs\<id>\app --host 127.0.0.1 --port 18081
```

The API exposes `GET/POST/PUT/DELETE /todos` and `/todos/{id}`, Pydantic validation, 404 and
422 handling, in-memory storage, and Swagger UI at `/docs`. The deterministic E2E browser
suite (`tests/todo-journey.e2e.ts`) walks the CRUD journey plus the 404 and 422 responses on
the fallback app, and the live CrewAI SDLC journey (`tests/crewai-sdlc-journey.e2e.ts`)
exercises the workflow-generated app through its HTTP API and agent-driven Swagger UI.

---

## 9. Verify the build

```bash
python -m pytest -q
python -m pytest -m e2e -v
python -m ruff check --extend-ignore EXE002 crewai_sdlc_poc/src crewai_sdlc_poc/tests
python -m compileall -q crewai_sdlc_poc/src crewai_sdlc_poc/tests
python -m crewai_sdlc_poc.cli test-report
```

Observed in this branch (2026-12-25, `crewai_sdlc_poc/docs/execution-report.md`): host
default suite **205 passed / 1 skipped / 4 E2E deselected** (206 collected, 210 total);
opt-in CLI-subprocess E2E **4 passed** (`python -m pytest -m e2e -v`); `test-report`
regenerated with `real_crewai_executed: false` (it covers the mocked/unit suite only);
Docker validation suite 198 passed / 1 skipped (earlier closeout, image
`crewai-sdlc-validation:local`). The default E2E selector excludes the `live_sdlc` tag.

Recorded journey, subtitles, and Allure (browser-level, separate from the Python suite):

```bash
npm run test:e2e        # deterministic Swagger UI Todo journeys (CRUD, 404, 422) with video (excludes live_sdlc)
npm run report:allure   # builds the Allure 3 report in allure-report/
npx allure open allure-report  # serve and view the Allure 3 report
npm run verify:journey  # both in order
npm run test:e2e:live   # real CrewAI SDLC journey (needs OPENAI_API_KEY; spends credits)
```

The e2e reporter (`scripts/allure-reporter.mjs`) writes WebVTT from `test.step` timings into
`allure-results/` alongside the copied video, muxes a captioned MP4 with embedded `mov_text`
subtitles (`scripts/embed-subtitles.mjs`), and emits Allure steps with the same names. The
live journey (`tests/crewai-sdlc-journey.e2e.ts`, `live_sdlc` tag) was verified on
2026-12-25: 1 passed in 430.51s; real CrewAI Flow on `deepseek-v4.1-flash` through OpenCode
Console Go reached `completed`; generated pytest 13 passed, Ruff clean, readiness passed,
review blocking false; artifacts `<id>-video.webm`, `<id>-subtitles.vtt`,
`<id>-captioned.mp4`, `<id>-narrated.mp4` (burned-in subtitles + synthesized voiceover),
`<id>-result.json`, and the Allure result with 4 attachments.
The video is a continuous recording of a read-only live dashboard (`tests/sdlc-dashboard.ts`)
that mirrors `workflow.json` and artifacts during the CLI workflow — stages, approval gates,
validation, review — followed by the generated app's Swagger UI.

---

## 10. Where to change what

| To change | Edit |
|---|---|
| Agent roles/goals | `crewai_sdlc_poc/src/crewai_sdlc_poc/agents.py` |
| Stage prompts/outputs | `crewai_sdlc_poc/src/crewai_sdlc_poc/tasks.py` |
| Crew composition / runner | `crewai_sdlc_poc/src/crewai_sdlc_poc/crews/sdlc_crews.py` |
| Stage order, gates, repair loop | `crewai_sdlc_poc/src/crewai_sdlc_poc/flows/sdlc_flow.py` |
| State fields/transitions | `crewai_sdlc_poc/src/crewai_sdlc_poc/state.py` |
| Validation/sandbox behavior | `crewai_sdlc_poc/src/crewai_sdlc_poc/tools/sandbox_tools.py` |
| Approval/rejection | `crewai_sdlc_poc/src/crewai_sdlc_poc/tools/approval_tools.py` |
| CLI commands | `crewai_sdlc_poc/src/crewai_sdlc_poc/cli.py` |
| LLM factory/model/endpoint | `crewai_sdlc_poc/src/crewai_sdlc_poc/llm.py` |
| Recorded browser journey | `tests/todo-journey.e2e.ts`, `e2e.config.ts`, `scripts/*.mjs` |
| Live CrewAI journey | `tests/crewai-sdlc-journey.e2e.ts` |
| Subtitles / embedded MP4 / Allure | `scripts/subtitles.mjs`, `scripts/embed-subtitles.mjs`, `scripts/allure-reporter.mjs` |

Contributor workflow for changes: work in a branch/worktree, use `brainstorming` →
`writing-plans` for design, TDD per task, spec and quality reviews, fresh verification, then
a PR. Cloud deployment, image publishing, and credential creation require explicit approval.

---

## 11. Troubleshooting

| Symptom | Cause / fix |
|---|---|
| `waitForResponse` times out | Swagger operation not expanded; tap the operation button before **Try it out**. |
| Ruff `EXE002` on bind mounts | Already ignored via `--extend-ignore EXE002`. |
| Docker exit 125/126/127 | Infrastructure/tool failure; recorded as `TOOL_FAILURE`, no repair. Set `ALLOW_HOST_SANDBOX_TESTS=true` with Docker absent. |
| `PermissionError` on `workflow.json` | Transient Windows file lock; retry the CLI command. |
| Stale `allure-results/` | `allure generate --clean` clears only the output dir; delete `allure-results/` before a fresh recording. |
| Pytest live test skipped | `CREWAI_LIVE_TEST=true`, `MODEL`, and a provider credential are all required; the recorded real-LLM evidence is the `live_sdlc` E2E journey. |
| Live journey fails `OPENAI_API_KEY is required` | Export the key before `npm run test:e2e:live`; the test maps `OPENAI_API_KEY` to the CLI's `OPENCODE_API_KEY`. |
| Stage returns empty / no structured output | Reasoning models (e.g. `hy4-flash`) can exhaust the 65,536-token output budget; use the default non-reasoning `deepseek-v4.1-flash`. |
| Docker validation missing Ruff/pytest/FastAPI | Set `CREWAI_VALIDATION_DOCKER_IMAGE=crewai-sdlc-validation:local`; the bare `python:3.13-slim` image lacks tooling. |
| Workflow pauses unexpectedly | Check `workflow.json` approvals; use `approve`/`reject` then `resume`. |

---

## 12. Honest limitations

- Real LLM evidence is the `live_sdlc` E2E journey (2026-12-25, `deepseek-v4.1-flash`,
  OpenCode Console Go); the separate pytest `live_crewai` opt-in test still skips without
  `CREWAI_LIVE_TEST=true`, `MODEL`, and a provider credential.
- `generated_todo_app/` is a deterministic fallback, not agent-produced code; the live
  journey's generated app comes from a real run.
- Langfuse trace delivery to a live instance is untested (tracing tests use fakes; the
  smoke check is provider-free).
- The default Docker sandbox image (`python:3.13-slim`) lacks validation tooling unless
  `CREWAI_VALIDATION_DOCKER_IMAGE` selects `crewai-sdlc-validation:local`.
- A live LLM run takes several minutes and spends model credits; it is excluded from the
  default `npm run test:e2e` via the `live_sdlc` tag.
- Cloud deployment is out of scope.
