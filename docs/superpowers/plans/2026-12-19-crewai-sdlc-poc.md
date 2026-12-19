# CrewAI AI-Native SDLC POC Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:subagent-driven-development` or `superpowers:executing-plans` after plan approval. Steps use checkbox syntax for tracking.

**Goal:** Build an executable CrewAI Flow POC that generates, validates, repairs, reviews, and gates a FastAPI Todo API with five agents and deterministic workflow controls.

**Architecture:** A typed Pydantic Flow owns stage transitions, persisted state, retries, approval gates, and evidence collection. Five CrewAI agents own Product Owner, Architect, Developer, QA, and Reviewer reasoning. Deterministic file, command, approval, and sandbox tools own filesystem and execution decisions. All generated code is written only inside a dedicated workspace and commands run only through an allowlisted execution backend.

**Tech Stack:** Python 3.13, CrewAI 1.15.54, CrewAI Flows, FastAPI, Pydantic 2, pytest, Ruff, Git, uv/venv, Docker or E2B where available.

**Spec:** `docs/crewai-poc/Complete Claude Code prompt.md`

## Global Constraints

- Use current CrewAI 1.15.x APIs; do not use deprecated sequential-only orchestration for the main workflow.
- Use a Pydantic typed state and persistent state that can be resumed.
- Never let an LLM decide whether syntax, lint, pytest, startup, or approval checks succeeded.
- Never execute generated code outside the dedicated generated workspace or an approved isolated backend.
- Maximum three implementation repair attempts.
- Stop at architecture approval and final human approval; support APPROVE and REJECT.
- Mock all LLM outputs in orchestration unit tests.
- Do not fabricate real agent or test results.

## Review Focus

- Missing approvals must leave the workflow pending, never advance directly to implementation or completion.
- Any `compile`, lint, pytest, startup, or sandbox failure must use the real exit code and captured output.
- Repair attempts must stop at three and preserve the last evidence.
- Invalid Todo IDs must return HTTP 404 and invalid models must return HTTP 422.
- Completion must require both approvals, passing tests, successful startup, and no blocking review finding.

---

## Task 1: Create project structure and dependency configuration

**Files:**
- Create: `crewai_sdlc_poc/pyproject.toml`
- Create: `crewai_sdlc_poc/.env.example`
- Create: `crewai_sdlc_poc/README.md`
- Create: `crewai_sdlc_poc/src/crewai_sdlc_poc/__init__.py`
- Create: `crewai_sdlc_poc/tests/.gitkeep`

**Interfaces:**
- Produces: a packageable Python project and documented dependency/credential setup.

- [ ] Create `crewai_sdlc_poc/pyproject.toml` with Python `>=3.10`, `crewai==1.15.54`, FastAPI, Pydantic 2, pytest, pytest-asyncio, httpx, Ruff, and python-dotenv.
- [ ] Configure Ruff line length `100`, pytest testpaths `tests`, and package discovery for `src`.
- [ ] Create `.env.example` with LLM provider variable placeholders and no real credentials.
- [ ] Write a README skeleton with install, test, workflow, approval, API, and credential commands.
- [ ] Run `python -m pip install -e crewai_sdlc_poc[dev]`.
- [ ] Run `python -c "import crewai, fastapi, pytest, ruff"` and verify imports without credentials.

## Task 2: Implement typed workflow state and persistence

**Files:**
- Create: `crewai_sdlc_poc/src/crewai_sdlc_poc/state.py`
- Create: `crewai_sdlc_poc/src/crewai_sdlc_poc/storage.py`
- Test: `crewai_sdlc_poc/tests/test_state.py`

**Interfaces:**
- Produces: `WorkflowState`, `WorkflowStatus`, `StageStatus`, `ApprovalDecision`, and JSON persistence helpers.
- Consumes: Pydantic 2.

- [ ] Write tests asserting initial status, explicit transitions, approval decisions, and JSON round-trip persistence.
- [ ] Run `pytest tests/test_state.py -v` and verify it fails because the state module is absent.
- [ ] Implement `WorkflowState` with workflow ID, stage, status, architecture/final approvals, implementation status, test results, retry count, review result, error details, and artifact paths.
- [ ] Implement atomic JSON load/save and resumable state lookup.
- [ ] Run `pytest tests/test_state.py -v` and verify it passes.

## Task 3: Implement deterministic file, command, and approval tools

**Files:**
- Create: `crewai_sdlc_poc/src/crewai_sdlc_poc/tools/file_tools.py`
- Create: `crewai_sdlc_poc/src/crewai_sdlc_poc/tools/command_tools.py`
- Create: `crewai_sdlc_poc/src/crewai_sdlc_poc/tools/approval_tools.py`
- Create: `crewai_sdlc_poc/src/crewai_sdlc_poc/tools/sandbox_tools.py`
- Test: `crewai_sdlc_poc/tests/test_tools.py`

**Interfaces:**
- Produces: `read_text`, `write_text`, `run_allowlisted_command`, `apply_approval`, and `SandboxResult`.
- Consumes: workspace root paths and approved command allowlists.

- [ ] Write tests covering path traversal rejection, allowed command capture, nonzero exit capture, approval rejection, and approval resume.
- [ ] Implement workspace-only file reads/writes and no shell execution.
- [ ] Implement `run_allowlisted_command(command, cwd, timeout)` with exact stdout, stderr, exit code, and duration.
- [ ] Implement Docker sandbox execution when Docker is available and otherwise block execution unless `ALLOW_HOST_SANDBOX_TESTS=true` is explicitly set for the POC.
- [ ] Implement approval persistence for architecture and final decisions.
- [ ] Run `pytest tests/test_tools.py -v` and verify it passes.

## Task 4: Configure the five CrewAI agents and structured tasks

**Files:**
- Create: `crewai_sdlc_poc/src/crewai_sdlc_poc/agents.py`
- Create: `crewai_sdlc_poc/src/crewai_sdlc_poc/tasks.py`
- Test: `crewai_sdlc_poc/tests/test_agents.py`

**Interfaces:**
- Produces: five callable agents and five stage crews/tasks.
- Consumes: configured CrewAI 1.15.54 `Agent`, `Task`, `Crew`, and Pydantic output models.

- [ ] Write tests using mocked Crew/Task objects and asserting exactly five agents and stage task dependencies.
- [ ] Implement Product Owner, Software Architect, Backend Developer, QA Engineer, and Code Reviewer roles with explicit goals and backstories.
- [ ] Implement structured task descriptions for requirements, design, implementation, tests, repair, and review.
- [ ] Disable delegation in stage agents unless a task explicitly requires a nested crew.
- [ ] Run `pytest tests/test_agents.py -v` and verify it passes.

## Task 5: Implement the CrewAI Flow and stage transitions

**Files:**
- Create: `crewai_sdlc_poc/src/crewai_sdlc_poc/flows/sdlc_flow.py`
- Create: `crewai_sdlc_poc/src/crewai_sdlc_poc/crews/sdlc_crews.py`
- Create: `crewai_sdlc_poc/src/crewai_sdlc_poc/cli.py`
- Test: `crewai_sdlc_poc/tests/test_flow.py`

**Interfaces:**
- Produces: typed `SDLCFlow[WorkflowState]`, stage listeners/routers, approval pause/resume, and CLI commands.
- Consumes: state, agents, tasks, file tools, command tools, and approval tools.

- [ ] Write tests for successful flow, requirements failure, architecture rejection, test failure, repair success, retry exhaustion, review rejection, final rejection, tool failure, and successful completion.
- [ ] Implement requirements and architecture stages with persisted artifact paths.
- [ ] Implement architecture approval pause and explicit resume handling.
- [ ] Implement implementation and QA stage crews.
- [ ] Implement deterministic validation and review routers.
- [ ] Implement final approval pause and completion only after every completion condition is true.
- [ ] Run `pytest tests/test_flow.py -v` and verify mocked tests pass.

## Task 6: Implement bounded repair and code review remediation

**Files:**
- Create: `crewai_sdlc_poc/src/crewai_sdlc_poc/policies/retry_policy.py`
- Create: `crewai_sdlc_poc/src/crewai_sdlc_poc/policies/review_policy.py`
- Test: `crewai_sdlc_poc/tests/test_repair.py`

**Interfaces:**
- Produces: deterministic repair retry decisions and blocking review decisions.
- Consumes: `CommandResult`, review findings, and workflow retry count.

- [ ] Write tests for repair success on attempt two, retry exhaustion on attempt three, blocking review rejection, and escalation when review remains unresolved.
- [ ] Implement `MAX_REPAIR_ATTEMPTS = 3`.
- [ ] Send actual compile/lint/pytest/stderr text to the Developer repair task.
- [ ] Implement review severity classification and stop on critical or blocking findings.
- [ ] Run `pytest tests/test_repair.py -v` and verify it passes.

## Task 7: Generate and validate the Todo API

**Files:**
- Create: `crewai_sdlc_poc/generated_todo_app/` as runtime output
- Create: `crewai_sdlc_poc/tests/test_todo_api.py`
- Create: `crewai_sdlc_poc/tests/test_validation.py`

**Interfaces:**
- Produces: generated Todo FastAPI app and generated API pytest tests.
- Consumes: approved requirements/design and Developer/QA outputs.

- [ ] Add deterministic fallback fixtures that can generate a known-valid Todo API if LLM credentials are absent.
- [ ] Run the generated API tests against `GET`, `POST`, `PUT`, `DELETE`, 404, and 422 behavior.
- [ ] Run Python syntax compilation, Ruff, pytest, and startup smoke checks.
- [ ] Verify `/docs` or `/openapi.json` is available.
- [ ] Add a controlled failing test fixture and demonstrate bounded repair success or escalation.
- [ ] Run `pytest tests/test_todo_api.py tests/test_validation.py -v` and record actual results.

## Task 8: Add execution reports, README, and CLI approval commands

**Files:**
- Create: `crewai_sdlc_poc/reports/`
- Create: `crewai_sdlc_poc/docs/execution-report.md`
- Modify: `crewai_sdlc_poc/README.md`
- Create: `crewai_sdlc_poc/src/crewai_sdlc_poc/reporting.py`

**Interfaces:**
- Produces: workflow coverage, command evidence, approval evidence, and final status reports.

- [ ] Implement exact CLI commands for requirements, architecture approval, resume, reject, status, and test execution.
- [ ] Document mock execution versus real CrewAI execution.
- [ ] Record command exit codes, stdout, stderr, durations, and timestamps.
- [ ] Produce workflow coverage and acceptance-criteria evidence.
- [ ] Run `python -m crewai_sdlc_poc.cli --help` and verify listed commands.

## Task 9: Run final verification and code review

**Files:**
- Modify: `crewai_sdlc_poc/README.md`
- Create: `crewai_sdlc_poc/docs/execution-report.md`

- [ ] Run the complete orchestrator unit suite.
- [ ] Run syntax compilation on the POC and generated app.
- [ ] Run Ruff on POC and generated app.
- [ ] Run all pytest suites.
- [ ] Run a real CrewAI flow if credentials are configured; otherwise mark it blocked and report the missing provider credential.
- [ ] Run a startup smoke test for the generated Todo API.
- [ ] Compare implemented acceptance criteria against verification evidence.
- [ ] Commit the POC only after no high-confidence blocking defect remains.
