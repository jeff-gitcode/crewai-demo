# System Architecture — crewai-demo

- **Repository:** `jeff-gitcode/crewai-demo` (workspace root, branch `master`)
- **Executable system:** CrewAI AI-Native SDLC POC (`crewai_sdlc_poc`) in the git worktree `.worktrees/crewai-sdlc-poc` (branch `feature/langfuse-local`)
- **Exploration method:** `gitnexus-exploring` workflow — repository binding, concept queries, graph contexts, cluster/process inventory, then source verification
- **Indexes used:** workspace index (`4,715` nodes, `7,509` edges, `107` clusters, `266` flows; indexed commit `37604f7`, up to date) and POC worktree index (`1,260` nodes, `2,575` edges, `62` clusters, `83` flows)
- **Document date:** 2026-12-25

> **Scope note.** The workspace root is a documentation/skills/tooling repository. The runnable system described in this document is the CrewAI SDLC POC, which lives in the ignored worktree `.worktrees/crewai-sdlc-poc` (a separate branch, `feature/langfuse-local`) because `.worktrees/` is git-ignored in the root repo. The root GitNexus index therefore covers docs, `.github` skills, and `tools/` catalogs; the POC worktree was indexed separately to explore the application graph.

---

# Part 1 — System Architecture

## 1. Purpose and system context

`crewai-sdlc-poc` is a proof-of-concept AI-native software delivery orchestrator. An operator supplies one natural-language objective (for example, "Build a FastAPI Todo REST API"). A deterministic **CrewAI Flow** drives five specialist agents through requirements, architecture, implementation, QA, and review, pauses at human approval gates, validates the generated code with real tools, and completes only when every deterministic completion condition holds.

The central design rule is: **agents propose, deterministic code decides.** Agents produce structured stage outputs only. Stage transitions, gates, retries, validation, persistence, and approval state are owned by Python code, not by agent conversation.

### System context

```mermaid
flowchart LR
    Operator([Operator])
    CLI["CLI<br/>crewai_sdlc_poc.cli"]
    Flow["SDLCFlow<br/>flows/sdlc_flow.py"]
    Crews["CrewStageRunner<br/>crews/sdlc_crews.py"]
    Agents["5 CrewAI Agents<br/>Product Owner · Architect · Developer<br/>QA Engineer · Code Reviewer"]
    LLM["LLM provider<br/>OpenCode Console Go"]
    Artifacts[("Workflow workspace<br/>.sdlc-runs/&lt;id&gt;/")]
    Sandbox["Validation sandbox<br/>Docker validation image<br/>or explicit host opt-in"]
    Langfuse["Langfuse<br/>trace crewai-sdlc-run"]
    Reports[("Evidence JSON<br/>crewai_sdlc_poc/reports/")]
    Generated["Generated Todo API<br/>FastAPI app"]

    Operator -->|start/resume/approve/reject/status| CLI
    CLI --> Flow
    Flow --> Crews
    Crews --> Agents
    Agents --> LLM
    Flow <--> Artifacts
    Flow --> Sandbox
    Sandbox --> Generated
    Flow -.->|optional tracing| Langfuse
    CLI --> Reports
```

### External interfaces

| Interface | Direction | Protocol / contract |
|---|---|---|
| Operator ↔ CLI | inbound | `argparse` subcommands; JSON report on stdout; exit codes `0/1/2` |
| CLI ↔ Flow | internal | Python calls (`create_workflow`, `run_workflow`, `run_traced_kickoff`) |
| Flow ↔ CrewAI | internal | one single-task sequential `Crew` per stage; Pydantic output models |
| Flow ↔ LLM | outbound (through CrewAI) | OpenAI-compatible endpoint; `OPENCODE_API_KEY`, `MODEL`, default `deepseek-v4.1-flash` |
| Flow ↔ filesystem | read/write | workspace-only text files under `.sdlc-runs/<workflow-id>/` |
| Flow ↔ sandbox | outbound subprocess | allowlisted commands in Docker (`--network none`); host execution only with explicit opt-in |
| Flow ↔ Langfuse | outbound (optional) | OpenTelemetry spans through `CrewAIInstrumentor` + Langfuse span `crewai-sdlc-run` |
| CLI ↔ evidence | write | atomic JSON reports under `crewai_sdlc_poc/reports/` |

## 2. Layered architecture

```mermaid
flowchart TB
    subgraph L1["Interface layer"]
        CLI["cli.py<br/>start · resume · status · approve · reject<br/>approve-*/reject-* · test-report"]
    end
    subgraph L2["Orchestration layer"]
        FLOW["SDLCFlow<br/>listeners, routers, approval pauses,<br/>remediation loop, state guards"]
        STATE["WorkflowState / enums<br/>state.py"]
        STORAGE["Atomic JSON persistence<br/>storage.py"]
    end
    subgraph L3["AI workforce layer"]
        RUNNER["StageRunner protocol + CrewStageRunner<br/>crews/sdlc_crews.py"]
        AGENTS["AgentRoster (5 roles)<br/>agents.py"]
        TASKS["6 Tasks + output models<br/>tasks.py"]
        LLM["LLM factory<br/>llm.py"]
    end
    subgraph L4["Deterministic control layer"]
        POLICIES["retry_policy · review_policy"]
        TOOLS["file_tools · command_tools<br/>sandbox_tools · approval_tools"]
    end
    subgraph L5["Generated runtime layer"]
        APP["Workflow app/ directory<br/>generated Todo FastAPI code + tests"]
        READY["Fixed readiness probe<br/>test_readiness.py"]
        DEMO["generated_todo_app<br/>deterministic fallback app"]
    end
    subgraph L6["Observability & evidence layer"]
        TRACE["tracing.py · smoke_tracing.py"]
        REPORT["reporting.py"]
    end

    CLI --> FLOW
    CLI --> TOOLS
    CLI --> TRACE
    CLI --> REPORT
    FLOW --> STATE
    FLOW --> STORAGE
    FLOW --> RUNNER
    FLOW --> POLICIES
    FLOW --> TOOLS
    RUNNER --> AGENTS
    RUNNER --> TASKS
    AGENTS --> LLM
    FLOW --> APP
    FLOW --> READY
    APP --> DEMO
    FLOW -.-> TRACE
```

| Layer | Responsibility | Key files |
|---|---|---|
| Interface | Parse commands, load/persist approvals, print JSON report, write command evidence | `cli.py` |
| Orchestration | Own stage transitions, approval gates, bounded repair loop, completion invariants | `flows/sdlc_flow.py`, `state.py`, `storage.py` |
| AI workforce | Role definitions, task prompts, structured Pydantic outputs, per-stage crew execution | `agents.py`, `tasks.py`, `crews/sdlc_crews.py`, `llm.py` |
| Deterministic control | File confinement, command allowlist, Docker/host sandbox, review/retry policy, approval validation | `tools/`, `policies/` |
| Generated runtime | Workspace containing LLM-generated FastAPI app/tests plus orchestrator readiness probe | `.sdlc-runs/<id>/app/`, `generated_todo_app/` |
| Observability & evidence | Optional Langfuse traces, smoke verification, execution/test/CLI evidence | `tracing.py`, `smoke_tracing.py`, `reporting.py` |

## 3. Component inventory

| Component | Location (under `.worktrees/crewai-sdlc-poc/crewai_sdlc_poc/`) | Responsibility |
|---|---|---|
| CLI | `src/crewai_sdlc_poc/cli.py` | Subcommand entry point; drives workflow lifecycle; emits approval evidence JSON |
| SDLC Flow | `src/crewai_sdlc_poc/flows/sdlc_flow.py` | Stage listeners, routers, validation, remediation, review, completion, tracing wrapper |
| Stage Runner | `src/crewai_sdlc_poc/crews/sdlc_crews.py` | Implements `StageRunner`; rebuilds crews/tasks per kickoff; validates structured outputs |
| Agents | `src/crewai_sdlc_poc/agents.py` | Five `crewai.Agent` roles in an immutable `AgentRoster`; delegation disabled |
| Tasks & models | `src/crewai_sdlc_poc/tasks.py` | Six stage tasks with `output_pydantic` schemas and explicit input placeholders |
| State model | `src/crewai_sdlc_poc/state.py` | Typed workflow state, enums, guarded transitions |
| Persistence | `src/crewai_sdlc_poc/storage.py` | Atomic JSON save/load, resumable-state discovery |
| Approval tools | `src/crewai_sdlc_poc/tools/approval_tools.py` | Single validated architecture/final approval/rejection paths |
| File tools | `src/crewai_sdlc_poc/tools/file_tools.py` | Workspace-confined UTF-8 read/write |
| Command tools | `src/crewai_sdlc_poc/tools/command_tools.py` | Command allowlist and subcommand rules |
| Sandbox tools | `src/crewai_sdlc_poc/tools/sandbox_tools.py` | Docker-first execution, host opt-in with secret scrubbing, tool preflight |
| Policies | `src/crewai_sdlc_poc/policies/retry_policy.py`, `review_policy.py` | Repair budget (3), failure formatting, blocking-finding classification |
| Tracing | `src/crewai_sdlc_poc/tracing.py` | Langfuse config, initialization, CrewAI instrumentation, flush |
| Smoke tracing | `src/crewai_sdlc_poc/smoke_tracing.py` | Provider-free Flow smoke test proving trace arrival in Langfuse |
| LLM factory | `src/crewai_sdlc_poc/llm.py` | Optional CrewAI LLM from `OPENCODE_API_KEY` / `MODEL` |
| Reporting | `src/crewai_sdlc_poc/reporting.py` | Command execution evidence, test report, CLI evidence append |
| Live verification | `src/crewai_sdlc_poc/live_verification.py` | Opt-in guard for live CrewAI tests |
| Deterministic Todo app | `src/crewai_sdlc_poc/generated_todo_app/main.py`, `fallback.py` | Known-valid fallback Todo API and composition root |
| Validation image | `Dockerfile.validation`, `build-validation-image.ps1` | `crewai-sdlc-validation:local` with Python 3.13 + toolchain |

## 4. Runtime and artifact flow

```mermaid
sequenceDiagram
    actor Op as Operator
    participant CLI as CLI
    participant Flow as SDLCFlow
    participant Runner as CrewStageRunner
    participant FS as Workflow workspace
    participant SB as Sandbox
    participant LF as Langfuse

    Op->>CLI: start --objective ...
    CLI->>FS: create .sdlc-runs/{workflow-id}/objective.txt + workflow.json
    CLI->>LF: initialize client + span crewai-sdlc-run (optional)
    CLI->>Flow: kickoff with persisted state
    Flow->>Runner: requirements(objective)
    Runner-->>Flow: RequirementsOutput
    Flow->>FS: requirements.md + stage=architecture
    Flow->>Runner: design(objective, requirements)
    Runner-->>Flow: DesignOutput
    Flow->>FS: design.md + status=waiting_architecture_approval
    Flow-->>CLI: paused workflow state
    CLI-->>Op: JSON report (approval evidence)
    CLI->>LF: flush (optional)

    Op->>CLI: approve --kind architecture --action APPROVE
    CLI->>FS: workflow.json (architecture_approval=approved)
    Op->>CLI: resume --workflow-id ...
    CLI->>Flow: kickoff from persisted state
    Flow->>Runner: implementation(objective, requirements, design)
    Runner-->>Flow: ImplementationOutput
    Flow->>FS: app/main.py + implementation files
    Flow->>Runner: tests(requirements, design, implementation)
    Runner-->>Flow: GeneratedTestsOutput
    Flow->>FS: app/test_*.py
    loop Remediation until validation passes and review has no blocking findings
        Flow->>SB: compileall, ruff, pytest, readiness probe
        SB-->>Flow: SandboxResult records (exit codes + output)
        alt Validation failed
            Flow->>Runner: repair(objective, requirements, design, implementation, evidence)
            Runner-->>Flow: RepairOutput
            Flow->>FS: corrected app files
        else Validation passed
            Flow->>Runner: review(requirements, design, implementation, tests)
            Runner-->>Flow: ReviewOutput
            opt Blocking findings
                Flow->>Runner: repair(objective, requirements, design, implementation, evidence)
                Runner-->>Flow: RepairOutput
                Flow->>FS: corrected app files
            end
        end
    end
    Flow->>FS: workflow.json + status=waiting_final_approval
    Flow-->>CLI: paused workflow state
    CLI-->>Op: JSON report (approval evidence)

    Op->>CLI: approve --kind final --action APPROVE
    Op->>CLI: resume --workflow-id ...
    CLI->>Flow: kickoff from persisted state
    Flow->>Flow: completion_gaps check
    Flow->>FS: stage=completed + status=completed
    Flow-->>CLI: completed workflow state
    CLI-->>Op: JSON report (approval evidence)
    CLI->>LF: flush quietly (optional)
```

### Workspace layout for one workflow

```text
.sdlc-runs/<workflow-id>/
├── objective.txt          # agent-neutral objective artifact
├── requirements.md        # rendered RequirementsOutput
├── design.md              # rendered DesignOutput
├── app/                   # generated implementation + tests + readiness probe
│   ├── main.py
│   ├── test_*.py
│   └── test_readiness.py  # fixed orchestrator probe
└── workflow.json          # atomic canonical state
```

`artifact_paths` keys are `objective`, `requirements`, `design`, `implementation:<relative-path>`, and `tests:<relative-path>`.

## 5. Workspace (repository root) architecture

The root `crewai-demo` repository is a **software-delivery workspace** that hosts the methodology, skill catalog, and POC documentation:

| Area | Contents | Role |
|---|---|---|
| Root docs | `README.md`, `docs/crewai-poc.md`, `docs/ai-native-sdlc*.md`, `docs/todo-api-sdlc-flow.md`, plans under `docs/superpowers/plans/` | Method, reference architecture, implementation plan, POC design history |
| Project skills | `.github/skills/jeff-*` (11 skills) | SDLC process skills: explore, implement, project generator, Python delivery, orchestrator, SDD tickets, infrastructure, security review, release observability, realmaster, web search |
| External skills | `.github/external-skills/anthropic/` (19 Anthropic Agent Skills, 424 tracked files) | Document, design, MCP, web-testing, and communication skills |
| External catalogs | `tools/anthropic-skills`, `tools/awesome-agent-skills`, `tools/awesome-claude-skills` | Cloned reference catalogs |
| Code intelligence | `.gitnexus/` (ignored), `AGENTS.md`, `CLAUDE.md`, `.claude/skills/gitnexus-*` | Graph index, operating instructions, six GitNexus workflow skills |
| POC worktrees | `.worktrees/crewai-sdlc-poc` (branch `feature/langfuse-local`), `.worktrees/langfuse` | The runnable POC and its Langfuse experiment; ignored by master repo |

## 6. Architectural invariants

1. **Flow-first orchestration.** Stage sequence, routes, gates, and persistence live in `flows/sdlc_flow.py`; agent conversations never control transitions.
2. **Explicit upstream inputs.** Each stage receives artifact text through CrewAI kickoff inputs (`{objective}`, `{requirements}`, `{design}`, `{implementation}`, `{tests}`, `{failure_evidence}`) instead of CrewAI `context`, so no previous task output can leak into a later stage.
3. **Deterministic decisions.** Every pass/fail decision comes from validators, command exit codes, review-severity policies, and state guards — never from an LLM's self-assessment.
4. **Human approval gates cannot be bypassed.** Architecture and final gates are persisted waiting states; resumption re-derives the next step from persisted state.
5. **Resumable state is the source of truth.** `.sdlc-runs/<workflow-id>/workflow.json` is loaded on every CLI invocation, so each operation may run in a fresh process.
6. **Workspace confinement and allowlisted execution.** File tools refuse path escape; command execution is allowlisted and Docker-first with no network and no secret environment passthrough.
7. **Fail loudly, preserve evidence.** Unexpected stage exceptions are recorded as `FAILED` and re-raised; tool failures are distinguished from code failures and bypass repair.
8. **Tracing is non-functional.** Langfuse tracing wraps the kickoff but never changes approval/retry behavior; a flush failure is logged and cannot replace the workflow result.

---

# Part 2 — Detailed Design

## 7. Module design and dependency rules

```mermaid
flowchart LR
    cli --> flows
    cli --> crews
    cli --> llm
    cli --> reporting
    cli --> state
    cli --> storage
    cli --> tools
    cli --> tracing
    flows --> crews
    flows --> policies
    flows --> state
    flows --> storage
    flows --> tasks
    flows --> tools
    flows --> tracing
    crews --> agents
    crews --> tasks
    agents --> crewai
    tasks --> agents
    tasks --> policies
    policies --> tools
    tools --> state
    tools --> storage
```

- `cli.py` is the composition root. `_default_runner_factory()` lazily imports and builds `CrewStageRunner(build_llm())`; tests can inject `runner_factory` and `command_runner`.
- `flows/sdlc_flow.py` is the only module that mutates workflow stage/status and writes workflow artifacts; `crews`, `agents`, `tasks` never read persisted state.
- `tasks.py` depends on `agents.AgentRoster` and `policies.review_policy` (for `ReviewOutput.has_blocking_findings`).
- `state.py` has no dependencies on tools or CrewAI; `storage.py` depends only on `state`.
- `tools/approval_tools.py` depends on `state` + `storage`; `tools/command_tools.py` delegates to `tools/sandbox_tools.py`.
- `policies/*` are pure functions/dataclasses over tool result types.
- No `async` in the orchestration path; the only async code is the generated FastAPI app's lifespan helper.

## 8. AI workforce design

### 8.1 Agents (`agents.py`)

`build_agents(llm=None)` returns a frozen `AgentRoster` of five `crewai.Agent` instances. Every agent is built with `allow_delegation=False`, `verbose=False`, and the optional shared `llm`.

| Agent | Role constant | Goal | Produces |
|---|---|---|---|
| Product Owner | `PRODUCT_OWNER_ROLE` | Turn objective into complete, testable requirements and acceptance criteria | `requirements.md` |
| Software Architect | `SOFTWARE_ARCHITECT_ROLE` | Design a REST API with explicit endpoints, data models, error handling | `design.md` |
| Backend Developer | `BACKEND_DEVELOPER_ROLE` | Implement approved design as lint-clean Python; repair from evidence | `app/*.py` |
| QA Engineer | `QA_ENGINEER_ROLE` | Write pytest tests covering every acceptance criterion | `app/test_*.py` |
| Code Reviewer | `CODE_REVIEWER_ROLE` | Review quality/security/maintainability; classify findings | `review_result` |

### 8.2 Tasks and structured output models (`tasks.py`)

`build_stage_tasks()` creates six `Task` objects; `build_stage_crews()` wraps five of them into single-task sequential crews.

| Task | Input placeholders | Output model | Required fields / constraints |
|---|---|---|---|
| `requirements` | `{objective}` | `RequirementsOutput` | `summary`; `functional_requirements` min 1; `acceptance_criteria` min 1 |
| `design` | `{requirements}` | `DesignOutput` | `summary`; `endpoints` min 1 (`method`, `path`, `description`, `success_status`, `error_statuses`); `data_models` min 1; `error_handling` min 1 |
| `implementation` | `{objective}` `{requirements}` `{design}` | `ImplementationOutput` | `summary`; `files` min 1 (`SourceFile.path`, `SourceFile.content`); app object named `app` in `main.py` |
| `qa` | `{requirements}` `{design}` `{implementation}` | `GeneratedTestsOutput` | `files` min 1; `covered_acceptance_criteria` min 1 |
| `repair` | `{requirements}` `{design}` `{implementation}` `{failure_evidence}` | `RepairOutput` | `root_cause`; corrected `files` min 1 |
| `review` | `{requirements}` `{design}` `{implementation}` `{tests}` | `ReviewOutput` | `summary`; `findings: list[ReviewFinding]`; severity in `critical/blocking/major/minor` |

Task descriptions avoid literal braces (they are CrewAI format placeholders) and encode the lint contract the validator will enforce (F821 undefined names, F401 unused imports, UP035/UP045 Python 3.10+ typing).

### 8.3 Stage runner (`crews/sdlc_crews.py`)

- `StageRunner` is a `Protocol` with six methods: `requirements`, `design`, `implementation`, `tests`, `repair`, `review`.
- `CrewStageRunner` holds the `AgentRoster` and rebuilds tasks + crews on **every** kickoff (`_crew(stage)`), preventing stale CrewAI task state across runs.
- `repair()` builds a Developer-only `Crew` with the repair task.
- `_kickoff(crew, output_model, **inputs)` calls `crew.kickoff(inputs=inputs)`, extracts `result.pydantic`, and raises `StageOutputError` if the structured output is missing or the wrong type.
- Design note: `requirements()` receives `objective` but `requirements_stage` also validates output; the flow validates design-specific rules.

## 9. Orchestration state machine

### 9.1 State model (`state.py`)

`WorkflowState` is a Pydantic `BaseModel` with `validate_assignment=True`.

| Field | Type | Meaning |
|---|---|---|
| `workflow_id` | `str` | UUID4 default; canonical workflow identity |
| `stage` | `StageStatus` | `requirements → architecture → implementation → qa → review → completed` |
| `status` | `WorkflowStatus` | `pending`, `running`, `waiting_approval`, `waiting_architecture_approval`, `waiting_final_approval`, `completed`, `failed` |
| `requirements_approval` | `ApprovalDecision` | `pending` / `approved` / `rejected` |
| `architecture_approval` | `ApprovalDecision` | Human gate 1 |
| `final_approval` | `ApprovalDecision` | Human gate 2 |
| `implementation_status` | `str` | `pending` or `generated` |
| `test_results` | `dict` | Latest validation records (`passed`, `readiness_passed`, `tool_failure`, `checks`) |
| `retry_count` | `int` | Bounded repair attempts, ≥ 0 |
| `review_result` | `dict` | `summary`, `blocking`, `findings`, `revision_feedback` |
| `error_details` | `Any \| None` | Failure payload, revision feedback, escalation details |
| `artifact_paths` | `dict[str, str]` | Logical artifact key → workflow-relative path |

`SDLCFlowState(WorkflowState)` adds `id: str = ""` because CrewAI Flow requires an `id` field; persisted JSON uses `workflow_id` as canonical and strips `id` on save.

### 9.2 Transition guards

| Method | Guard |
|---|---|
| `advance_stage(target)` | Target must be the **immediately next** stage in the fixed list; backwards or skipped stages raise `ValueError` |
| `transition_status(target)` | Validated transition matrix; terminal `completed`/`failed` allow no outgoing transitions |
| `transition_status(COMPLETED)` | Requires `stage == completed` and `final_approval == approved` |
| `mark_failed(details)` | Transitions to `failed` first, then stores details (atomic on rejection) |
| `set_requirements_approval` | Requires stage `requirements` and status `pending`/`waiting_approval` |
| `set_architecture_approval` | Requires stage `architecture`, waiting status, and approved requirements |
| `set_final_approval` | Requires stage `review`, waiting status, and approved architecture |
| `increment_retry` | Increments `retry_count` |

### 9.3 Flow topology (`SDLCFlow`)

`SDLCFlow` extends `crewai.flow.flow.Flow[SDLCFlowState]` with `suppress_flow_events = True`, injected `runner`, `state_root`, and `command_runner` (default `run_allowlisted_command`).

| Listener / router | Trigger | Behaviour | Router output |
|---|---|---|---|
| `entry` → `route_entry` | Flow start/resume | Rebuilds next step from persisted state via `_entry_route` | `halt`, `requirements`, `architecture`, `implementation`, `qa`, `remediate`, `complete`, `pause` |
| `requirements_stage` | route `requirements` | Calls PO agent; validates non-blank summary/requirements/criteria; writes `requirements.md`; auto-sets requirements approved; advances to `architecture`; persists | `architecture` if not failed else `halt` |
| `architecture_stage` | route `architecture` | Sets `running`; reads objective + requirements (with revision feedback); calls Architect; validates endpoint/status contract; writes `design.md`; sets `waiting_architecture_approval`; persists | (listener ends — flow stops at gate) |
| `implementation_stage` | route `implementation` | Raises `PermissionError` unless architecture approved; sets `running` + stage `implementation`; calls Developer; writes files under `app/`; sets `implementation_status = "generated"` | `qa` or `halt` |
| `qa_stage` | route `qa` | Sets `running` + stage `qa`; calls QA; writes test files under `app/` | `remediate` or `halt` |
| `remediation_stage` | route `remediate` | Validation → bounded repair → review loop (section 10) | `final_gate` or `halt` |
| `final_gate_stage` | route `final_gate` | Sets `waiting_final_approval`; persists | (listener ends — flow stops at gate) |
| `completion_stage` | route `complete` | Runs `completion_gaps`; fails with `{unmet: gaps}` if any; else stage `completed`, status `completed`; persists | end |

### 9.4 Entry routing decision table (`_entry_route`)

| Persisted state | Route |
|---|---|
| `status` is `completed` or `failed` | `halt` |
| `stage == requirements` | `requirements` |
| `stage == architecture` and `status == waiting_architecture_approval` | `implementation` if architecture approved, else `pause` |
| `stage == architecture` otherwise | `architecture` |
| `stage == implementation` | `implementation` |
| `stage == qa` | `qa` |
| `stage == review` and `status == waiting_final_approval` | `complete` if final approved, else `pause` |
| `stage == review` otherwise | `remediate` |
| anything else | `halt` |

### 9.5 Completion conditions (`completion_gaps`)

A workflow may complete only when **all** of the following hold; otherwise the flow fails with the unmet list:

- `requirements_approval == approved`
- `architecture_approval == approved`
- `final_approval == approved`
- `implementation_status == "generated"`
- `test_results["passed"]` is truthy
- `test_results["readiness_passed"]` is truthy
- `review_result` exists and `review_result["blocking"]` is false

### 9.6 Rejection and revision design

`tools/approval_tools.py` defines the single validated rejection path `apply_rejection(state, feedback, final=...)`:

1. Feedback must be non-blank.
2. Architecture rejection requires `stage == architecture` and `status == waiting_architecture_approval`; final rejection requires `stage == review` and `status == waiting_final_approval`.
3. It marks the gate decision `rejected`, transitions status to `running`, and stores:
   ```json
   {"revision_required": true, "gate": "architecture|final", "feedback": "..."}
   ```
4. A rejection never advances or completes the workflow.

`apply_approval(...)` normalizes kind (`architecture|final`) and action (`APPROVE|REJECT`), supports positional argument order `(state_or_path, kind, action)` and accepts keyword aliases. When given a path it loads state, applies the action, and atomically saves back.

Revision feedback consumption:

- `_revision_feedback()` reads queued feedback without clearing it.
- `architecture_stage` appends feedback to the requirements input via `with_revision_feedback(...)`, then consumes it after the design kickoff.
- `remediation_stage` passes feedback into validation evidence, re-review implementation input, and repair evidence; then consumes it after the review/repair kickoff.
- If a tool failure occurs before any kickoff consumes feedback, `_fail_tool` preserves `revision_required` and `feedback` in `error_details` for a later resume.

## 10. Validation, repair, and review loop

### 10.1 Command checks (`_validate`)

Before checks run, the orchestrator writes the fixed `test_readiness.py` probe into `app/`. All checks run with `cwd = app/` and `workspace_root = app/` through the injected `command_runner` (default allowlisted sandbox runner).

| Order | Check name | Command | Timeout | Purpose |
|---|---|---|---|---|
| 1 | `syntax` | `python -m compileall -q .` | 120 s | Byte-compile all generated files |
| 2 | `lint` | `ruff check --extend-ignore EXE002 .` | 120 s | Lint clean; `EXE002` ignored for Windows bind mounts without executable bits |
| 3 | `tests` | `pytest -q` | 300 s | Generated tests pass |
| 4 | `readiness` | `pytest -q test_readiness.py` | 120 s | Fixed probe imports `main.app` and asserts `GET /openapi.json` → 200 |

Each check record stores `name`, `command`, and the full `SandboxResult` (`exit_code`, `stdout`, `stderr`, `duration`, `timestamp`, `timed_out`) plus a computed `passed` flag (`exit_code == 0 and not timed_out`).

`test_results` is persisted after every validation pass as:
```json
{
  "passed": true,
  "readiness_passed": true,
  "tool_failure": false,
  "checks": [ ... ]
}
```

### 10.2 Tool failure vs. code failure

- Exit codes `125`, `126`, `127` (when not timed out) are **tool failures** (container/runtime/allowlist/missing tool). The first such check stops validation, and the remediation stage marks the workflow `FAILED` with `error_details.status = "TOOL_FAILURE"`, check name, exit code, stdout, and stderr. Repair is **not** attempted for tool failures.
- Any other non-zero exit (including timeout exit `124` / `timed_out`) is treated as a generated-code failure and routed through bounded repair using the formatted evidence.

### 10.3 Remediation algorithm (`remediation_stage`)

```text
loop:
  validation = _validate()
  if validation.tool_failure:
      _fail_tool(...); return
  if not validation.passed:
      evidence = with_revision_feedback(validation.evidence, revision_feedback)
      if not _can_repair():          # retry_count >= 3
          _escalate("validation", evidence)
          _consume_revision_feedback()
          return
      _repair(evidence); _consume_revision_feedback(); continue
  blocking_evidence = _review(feedback=revision_feedback)
  _consume_revision_feedback()
  if blocking_evidence is None:
      return
  evidence = with_revision_feedback(blocking_evidence, revision_feedback)
  if not _can_repair():
      _escalate("review", evidence)
      return
  _repair(evidence)
```

- `_repair(evidence)` increments `retry_count`, calls `runner.repair(...)` with objective/requirements/design/current implementation/failure evidence, writes returned files into `app/`, and sets `implementation_status = "generated"`.
- `_review(feedback)` enters `review` stage, calls `runner.review(...)` with requirements/design/implementation/tests, computes blocking findings via `blocking_findings`, records `review_result` (`summary`, `blocking`, serialized findings, `revision_feedback`), and returns formatted blocking evidence or `None`.
- Budget: `MAX_REPAIR_ATTEMPTS = 3` shared across validation and review repairs, enforced by `policies.retry_policy.can_repair(retry_count)` (`0 <= retry_count < 3`).
- Exhaustion marks the workflow `FAILED` with `error_details.status = "HUMAN_INTERVENTION_REQUIRED"`, stage, retry count, and evidence.
- `_guard(stage)` context manager catches unexpected exceptions, marks the workflow failed with stage/exception type/message (unless already terminal), persists state, and re-raises.

### 10.4 Review severity policy (`policies/review_policy.py`)

- Severity normalization: `critical`, `blocking`, `blocker` → `blocking`; `major` and `minor` preserved; unknown values default to `minor`.
- Only `blocking` findings stop a clean review and trigger repair/escalation.
- `review_evidence()` renders one line per finding: `[blocking] <location>: <description>`.

### 10.5 Retry policy (`policies/retry_policy.py`)

- `RepairDecision(action="repair"|"complete"|"escalate", retry_count, evidence)`.
- `decide_repair(result, retry_count)`: exit 0 and not timed out → `complete`; otherwise `repair` while budget remains, else `escalate`.
- `format_command_result()` formats name, exit code, timeout flag, command, stdout, stderr for Developer repair evidence.

## 11. Persistence and artifact design (`storage.py`)

### 11.1 Atomic writes

`save_state(state, path)`:

- Accepts either argument order `(state, path)` or `(path, state)`.
- If `path` does not end in `.json`, treats it as a directory and writes `<workflow_id>.json` inside.
- Creates parent directories, writes to a `mkstemp` temporary file in the destination directory, calls `flush()` + `os.fsync()`, then atomically replaces the destination via `os.replace()`.
- Cleans up the temporary file if writing/replacing fails.

`atomic_save_json(data, path)` provides the same guarantee for arbitrary JSON.

### 11.2 Load and resume

- `load_state(path)` reads JSON and validates it with `WorkflowState.model_validate`.
- `find_resumable_state(directory, workflow_id=None)` scans `*.json` newest-first, skips unreadable/invalid files, filters by workflow ID if supplied, and returns the newest non-terminal (`not completed/failed`) workflow.
- Compatibility aliases: `save_workflow_state`, `load_workflow_state`, `get_resumable_state`, `atomic_save_state`.
- `run_workflow(state_root, workflow_id, runner, command_runner)` loads persisted state, creates `SDLCFlow`, calls `flow.kickoff(inputs={**stored.model_dump(), "id": stored.workflow_id})`, and returns `WorkflowState` with the Flow-only `id` excluded.

## 12. Deterministic tools and security boundaries

### 12.1 File tools (`tools/file_tools.py`)

- `read_text(workspace_root, path)` / `write_text(workspace_root, path, content)`.
- Resolves workspace and candidate paths (`expanduser`, relative-to-workspace when relative, `resolve`), then requires `candidate.relative_to(workspace)`; otherwise raises `ValueError("path escapes workspace root: ...")`.
- `write_text` creates parent directories and writes UTF-8.
- Flow uses `self._directory` for artifacts and `self._app_directory` for generated sources, so all writes stay under `.sdlc-runs/<workflow-id>/`.

### 12.2 Command allowlist (`tools/command_tools.py`)

`DEFAULT_ALLOWED_COMMANDS = ("python", "py", "pytest", "ruff", "uvicorn", "git")`. Disallowed commands return `SandboxResult(exit_code=126, stderr="command rejected: command or subcommand is not allowlisted", ...)`.

| Executable | Allowed forms |
|---|---|
| `python`, `py` | `-m compileall`, `-m pytest`, `-m ruff` only (argv[1] == `-m` and argv[2] in set) |
| `pytest` | any arguments |
| `ruff` | subcommand `check` or `format` |
| `uvicorn` | any arguments |
| `git` | subcommand `status`, `--version`, or `diff` |
| anything else | rejected (exit 126) |

`run_allowlisted_command()` accepts string commands (parsed with `shlex.split(..., posix=True)`) or argv sequences, resolves `workspace_root`/`cwd`, then delegates to `run_in_sandbox`.

### 12.3 Sandbox (`tools/sandbox_tools.py`)

`SandboxResult` is a Pydantic model with `extra="forbid"`: `exit_code`, `stdout`, `stderr`, `duration`, `timestamp`, `timed_out`.

Preconditions:
- Empty command → exit `2`.
- `cwd` outside `workspace_root` → exit `126`.
- Image resolved from `CREWAI_VALIDATION_DOCKER_IMAGE` or default `crewai-sdlc-validation:local`.

**Docker path** (when Docker is available):
1. Preflight required tools inside the image for `git`, `ruff`, `uvicorn`, `pytest`/`py`, and `python -m <module>` (except `compileall`). A missing tool returns exit `127` with `docker sandbox missing required tool: <tool>`.
2. Runs:
   ```text
   docker run --rm --name crewai-validation-<uuid>
     --network none --cpus 1 --memory 1g --pids-limit 128
     -v <workspace>:/workspace -w <container_cwd> <image> <argv>
   ```
3. Captures exact stdout/stderr/exit code.
4. On timeout, stops the container (`docker stop <name>`) and returns exit `124`, `timed_out=True`, with captured partial output.

**Host fallback path** (only when Docker is unavailable):
- Blocked unless `ALLOW_HOST_SANDBOX_TESTS=true`; otherwise exit `126` with `sandbox unavailable: Docker is unavailable and host execution is blocked`.
- Copies the environment and removes secret-looking names: explicit set (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `GOOGLE_API_KEY`, `GEMINI_API_KEY`, `AZURE_OPENAI_API_KEY`, `GROQ_API_KEY`, `MISTRAL_API_KEY`, `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `GITHUB_TOKEN`, `GH_TOKEN`) plus a regex over `(^|[_-])(KEY|TOKEN|SECRET|PASSWORD|CREDENTIAL)([_-]|$)` case-insensitively.
- Runs `subprocess.run(..., shell=False, env=safe_env)` with timeout; timeout → `124`/`timed_out=True`, `OSError` → `127`.

### 12.4 Validation image (`Dockerfile.validation`)

- Base: `python:3.13-slim`, installs `git`.
- `WORKDIR /workspace`, `ENV PYTHONPATH=/workspace/src`.
- Installs `fastapi`, `httpx`, `pytest`, `ruff`, `uvicorn`, `crewai==1.15.54`, `python-dotenv`, `langfuse>=4,<5`, `openinference-instrumentation-crewai`, `opentelemetry-sdk`, `opentelemetry-exporter-otlp-proto-http`.
- Imports all key modules at build time as a sanity check.
- `build-validation-image.ps1` builds the local image; `CREWAI_VALIDATION_DOCKER_IMAGE` overrides the selected image.

### 12.5 Approval tools (`tools/approval_tools.py`)

- `_normalize_kind`: accepts `architecture|architecture_decision|architectureapproval` and `final|final_decision|finalapproval`.
- `_normalize_action`: accepts `APPROVE`/`APPROVED`, `REJECT`/`REJECTED`.
- `apply_rejection(...)`: the only rejection implementation (details in §9.6).
- `apply_approval(...)`: loads state if a path is supplied, validates and applies decision, saves atomically. `reject` actions route through `apply_rejection`.

## 13. CLI contract (`cli.py`)

### 13.1 Subcommands

| Command | Required flags | Optional flags | Behaviour |
|---|---|---|---|
| `start` | `--objective` | `--state-root` (default `.sdlc-runs`), `--reports-dir` (default `crewai_sdlc_poc/reports`) | Create workflow + `objective.txt`, then execute until pause/completion/failure |
| `resume` | `--workflow-id` | `--state-root`, `--reports-dir` | Reload persisted state and continue |
| `status` | `--workflow-id` | `--state-root`, `--reports-dir` | Load and print persisted state report |
| `approve` | `--workflow-id`, `--kind architecture\|final`, `--action APPROVE\|REJECT` | `--feedback`, `--state-root`, `--reports-dir` | Record decision; REJECT uses validated revision path |
| `reject` | `--workflow-id`, `--kind architecture\|final` | `--feedback` (default "Rejected; revision required."), `--state-root`, `--reports-dir` | Reject via validated revision path |
| `approve-architecture` | `--workflow-id` | `--state-root`, `--reports-dir` | Shortcut for architecture approval |
| `approve-final` | `--workflow-id` | `--state-root`, `--reports-dir` | Shortcut for final approval |
| `reject-architecture` | `--workflow-id` | `--state-root`, `--reports-dir` | Shortcut for architecture rejection |
| `reject-final` | `--workflow-id` | `--state-root`, `--reports-dir` | Shortcut for final rejection |
| `test-report` | none | `--workflow-id`, `--state-root`, `--reports-dir`, repeated `--pytest-arg` | Run pytest/Ruff/compileall; write `test-report.json`; prints JSON |

### 13.2 Execution wrapper

- `main(argv=None, runner_factory=None, command_runner=None, write_evidence=False) -> int`.
- Sets `CREWAI_TRACING_ENABLED=false` by default unless already set.
- Captures real invocation metadata (`sys.orig_argv` or reconstructed argv), start timestamp, duration, stdout/stderr, exit code.
- `_execute(...)`: builds runner (injected or default `CrewStageRunner(build_llm())`), loads Langfuse config if available; if configured, calls `trace_cli_kickoff(...)` (initialize before kickoff so CrewAI spans are captured), otherwise calls `run_workflow` directly.
- Report output (`build_approval_evidence`) includes: `workflow_id`, `stage`, `status`, all three approval decisions, `error`, `artifacts`, `implementation_artifacts`, `test_artifacts`, `test_results`, `review_result`.
- Exit codes: `0` success/normal pause; `1` workflow status `failed` or failed test-report; `2` `FileNotFoundError`/`ValueError` (e.g. invalid gate/approval) or invalid approval command.
- When `write_evidence=True` (used by `python -m crewai_sdlc_poc.cli`), every non-`test-report` invocation appends a command record to `--reports-dir/cli-command-evidence.json`.
- `test-report` resolves project root layout across both `src/tests` and `crewai_sdlc_poc/src/tests` layouts and runs `python -m pytest -v --basetemp=.pytest-tmp`, `python -m ruff check --extend-ignore EXE002 <src> <tests>`, and `python -m compileall -q <src> <tests>`.

## 14. Tracing and observability design

### 14.1 Configuration (`tracing.py`)

| Variable | Default | Required | Purpose |
|---|---|---|---|
| `LANGFUSE_PUBLIC_KEY` | — | yes | Langfuse auth |
| `LANGFUSE_SECRET_KEY` | — | yes | Langfuse auth |
| `LANGFUSE_BASE_URL` | `http://localhost:3000` | no | Langfuse endpoint |
| `LANGFUSE_TRACING_ENVIRONMENT` | `local` | no | Trace environment attribute |

`load_langfuse_config()` raises `LangfuseConfigError` when either required key is blank. CLI treats a config error as "tracing disabled" and runs the workflow untraced.

### 14.2 Instrumentation

- `initialize_langfuse(config)` writes config back to env vars, calls `get_client()` first, then instruments CrewAI once per process under a lock using `CrewAIInstrumentor().instrument(skip_dep_check=True, use_event_listener=True)`. Dependency check is skipped because `crewai` is pinned and a metadata mismatch would silently skip instrumentation.
- `trace_kickoff(client, workflow_id, kickoff, environment=...)` wraps the kickoff in:
  - a Langfuse observation `crewai-sdlc-run` (`as_type="span"`), and
  - `propagate_attributes(metadata={"workflow_id": workflow_id, "environment": environment}, environment=environment)`.
- Only `workflow_id` and `environment` enter trace metadata; kickoff payload/result are deliberately excluded. `finally: flush_langfuse(client)` runs quietly; flush failure logs `Langfuse flush failed: <ExceptionType>` and never replaces the kickoff result/exception.
- `run_traced_kickoff()` wraps `trace_kickoff` using the configured environment.

### 14.3 Smoke verification (`smoke_tracing.py`)

`python -m crewai_sdlc_poc.smoke_tracing` runs a provider-free proof:

1. Load local `.env` (project root or cwd) without overriding existing vars.
2. Validate Langfuse config.
3. `check_http_ready(base_url)` → `GET /api/public/health` returns 200.
4. `initialize_langfuse` + `check_auth(client)` (`auth_check()`).
5. Trace `ProviderFreeFlow` (one `@start` method, no agent/task/LLM) inside `trace_cli_kickoff`; capture trace ID.
6. `flush_langfuse` then poll Langfuse observations API for a root observation named `crewai-sdlc-run` whose metadata `workflow_id` matches (up to 15 attempts × 2 s) — confirms the exact trace in Langfuse v4 `events_only` deployments.
7. Prints one status line per stage and returns 0 only if every stage passes; never prints credential values.

### 14.4 Observability signals

| Signal | Source | Healthy condition |
|---|---|---|
| Langfuse availability | `GET /api/public/health` | HTTP 200 |
| Credential validity | `auth_check()` | accepted |
| Export | explicit `flush()` | no failure |
| Trace arrival | root observation `crewai-sdlc-run` for workflow ID | exactly one, visible within ~30 s |
| CrewAI instrumentation | child Flow observations (`ProviderFreeFlow.kickoff`, `provider_free`) | present |
| Failure logging | `Langfuse flush failed: <ExceptionType>` | absent |

Known limits: live evidence covers a provider-free Flow smoke, not agent/task/LLM/tool spans; smoke confirmation depends on the Langfuse v4 observations API; local-only with no dashboards/alerts.

## 15. Evidence, reporting, and test architecture

### 15.1 Reporting (`reporting.py`)

- `execute_command(argv, cwd, timeout, env)` captures exit code, stdout, stderr, duration, timestamp; maps timeout → `124` and `OSError` → `127`.
- `write_json_report` / `write_execution_report` write formatted JSON.
- `append_command_evidence(path, evidence)` appends to `{"commands": [...]}` and **refuses** to overwrite corrupt/invalid JSON, raising `RuntimeError`.
- `generate_test_report(workflow_id, package_root, extra_pytest_args)` runs pytest, Ruff, and compileall and returns `{workflow_id, timestamp, passed, mode: "mocked/unit tests", real_crewai_executed: false, coverage, commands}`.
- `generate_workflow_coverage()` explicitly distinguishes mocked/unit coverage from real CrewAI execution and reports stages + approval gates.

### 15.2 Test layers

| Layer | Location / command | What it proves |
|---|---|---|
| Unit / flow tests (in-process fakes) | `crewai_sdlc_poc/tests/*.py` — 162 test functions | State guards, flow stages, approvals, rejection revision, repair budget, tools/sandbox, tracing, reporting, generated Todo API |
| Subprocess E2E (fake StageRunner) | `crewai_sdlc_poc/tests/e2e/` — `pytest -m e2e` | Real CLI parsing, real state files across processes, real validation commands, evidence files, real API smoke; agents are deterministic fakes |
| Live CrewAI opt-in (pytest) | `crewai_sdlc_poc/tests/test_live_crewai_optional.py` — marker `live_crewai` | Runs only with `CREWAI_LIVE_TEST=true`, `MODEL`, and a provider credential |
| Agent-driven E2E / browser journey | `tests/crewai-sdlc-journey.e2e.ts`, `e2e.config.ts`, `npm run test:e2e:live` | Real CrewAI Flow through completion, generated API CRUD, Swagger UI; Chromium target, video/trace, Allure/HTML/JUnit/CTRF reporters |
| Validation-image tests | `tests/test_validation_image.py`; `Dockerfile.validation` | Docker validation image has required tooling, Ruff clean, validation suite passes in container |
| Test report CLI | `python -m crewai_sdlc_poc.cli test-report` | Real command evidence written to `crewai_sdlc_poc/reports/test-report.json` |

### 15.3 Recorded verification state (from `crewai_sdlc_poc/docs/execution-report.md`, 2026-12-25)

- Verdict: **COMPLETE on real LLM E2E evidence**.
- Host suite: 205 passed, 1 skipped, 4 E2E deselected.
- Real LLM E2E journey (`tests/crewai-sdlc-journey.e2e.ts`): passed in 430.51 s; workflow reached `completed`; generated pytest 13 passed; Ruff clean; readiness passed; review blocking false.
- Docker validation suite (earlier closeout): 198 passed, 1 skipped.
- Host/Docker Ruff and compileall clean; API smoke: 10/10 checks passed.
- Credential hygiene: no provider credential in env/reports; report files contain no secret values.

### 15.4 Subprocess E2E design (`tests/e2e/`)

- Test-side `FakeRunner` with scripted stage outputs and a JSON call log; `_cli_entry.py` invokes real `cli.main(..., write_evidence=True)` in a subprocess; `conftest.py` provides isolated `state_root`, `reports_dir`, call-log path, `run_cli()`, and API server helpers.
- Environment per subprocess: `PYTHONPATH` includes `crewai_sdlc_poc/src`, `CREWAI_TRACING_ENABLED=false`, `ALLOW_HOST_SANDBOX_TESTS=true`, narrowed `PATH` so Docker is not selected, no provider credentials. Secret scrubbing still applies on host.
- Journeys: happy path, architecture rejection + revision feedback, interrupt/resume across processes, API smoke via `uvicorn` on ephemeral port.
- Design choice: a test-side driver avoids adding a test-only fake-runner switch to production CLI code.

## 16. Generated Todo API and readiness design

### 16.1 Workflow-generated app

The Flow writes the LLM's `ImplementationOutput.files` and `GeneratedTestsOutput.files` under `.sdlc-runs/<id>/app/`. Contract enforced by task prompts and validators:

- FastAPI app object `app` defined in `main.py` at the app workspace root.
- Endpoints follow approved design; POST/PUT declare 422; identifier paths declare 404; success status 2xx.
- `design` validation (`validate_design`) checks endpoint contracts deterministically before writing `design.md`.
- Readiness probe `test_readiness.py` is fixed orchestrator text (never LLM output): imports `main.app`, uses `TestClient`, asserts `GET /openapi.json` returns 200.

### 16.2 Deterministic fallback app (`generated_todo_app/`)

`generated_todo_app` is a known-valid FastAPI Todo API used as the deterministic demo/fallback and as the app booted by `e2e.config.ts`:

- `main.py`: `create_app(llm_app_factory=None, environ=None)` → `select_todo_app(...)`; module-level `app = create_app()`.
- `fallback.py`:
  - Models: `TodoCreate` (`extra="forbid"`, `title` 1–200 chars, `completed=False`), `TodoUpdate(TodoCreate)`, `Todo(id, title, completed)`.
  - Thread-safe `TodoStore` with `reset`, `list`, `get`, `create`, `update`, `delete`; defensive copies.
  - `select_todo_app`: uses an injected LLM factory only when provider credentials exist and factory is provided; otherwise returns the fallback app.
  - `create_fallback_app`: FastAPI app with lifespan that fails startup if `TODO_API_STARTUP_FAILURE` is set and resets the store; endpoints `GET /todos`, `GET /todos/{todo_id}`, `POST /todos` (201), `PUT /todos/{todo_id}`, `DELETE /todos/{todo_id}` (204); missing IDs → 404.

## 17. Extension and integration points

| Extension | Mechanism |
|---|---|
| Add/replace a stage | Add `StageStatus`, listener/router in `SDLCFlow`, `StageRunner` method, task + output model, and update `_entry_route` / `completion_gaps` |
| Swap agent LLM | Pass `llm=` to `build_agents`/`CrewStageRunner`; default factory reads `OPENCODE_API_KEY` + `MODEL` |
| Custom stage runner (tests/alternate backend) | Implement `StageRunner` protocol and inject `runner_factory` into `cli.main` / `run_workflow` |
| Alternate command execution | Inject `command_runner` into `run_workflow` / `cli.main`; must return a `SandboxResult`-compatible object |
| Validation environment | Override `CREWAI_VALIDATION_DOCKER_IMAGE`, or allow host mode with `ALLOW_HOST_SANDBOX_TESTS=true` |
| Tracing provider/config | Set `LANGFUSE_*` env vars; without keys workflow runs untraced |
| Observability smoke | `python -m crewai_sdlc_poc.smoke_tracing` (provider-free Flow trace confirmation) |
| Generated app composition | `generated_todo_app.main.create_app(llm_app_factory=...)` |

## 18. Failure modes, limitations, and risks

| Area | Failure / risk | Current handling |
|---|---|---|
| LLM output | Missing/wrong structured output | `StageOutputError` raised; `_guard` persists `FAILED` + re-raises |
| Output quality | Blank requirements, invalid endpoint status declarations | Deterministic validators fail and persist `FAILED` with problems |
| Validation | Generated code fails compile/lint/tests/readiness | Bounded repair with real stdout/stderr evidence (max 3) |
| Review | Blocking findings | Loop back to repair with finding evidence; escalate after budget |
| Tooling | Docker missing, missing image tools, allowlist rejection (125/126/127) | `TOOL_FAILURE` without repair; evidence preserved in `error_details` |
| Timeout | Command exceeds timeout | Exit 124 / `timed_out=True`; Docker container stopped; treated as repairable code failure (or failed check) |
| Approval | Invalid gate/decision or missing feedback | `ValueError` / CLI exit 2; state not advanced |
| Rejection feedback | Feedback dropped before use | Preserved in `error_details` until a revision kickoff consumes it; retained on tool failure |
| Persistence | Crash during write | Temp file + fsync + atomic `os.replace`; corrupt CLI evidence refuses overwrite |
| Tracing | Langfuse unavailable/flush failure | Tracing optional; flush failure logged, workflow outcome unchanged |
| Secrets | Secrets leaking to generated-code subprocesses | Docker path passes no env; host opt-in scrubs secret patterns; reports verified credential-free |
| Scope | POC only delivers Todo-like API stages; no multi-feature backlog, no CI/CD deployment | Documented POC verdict and limitations in execution report |
| Live evidence | Agent/task/LLM spans not verified live; smoke is provider-free | Stated in release/observability record |
| Windows/WSL | Worktree `.git` and index metadata use Windows paths | Root worktree git operations fail from WSL; local index rebuilt/registered for graph queries; `.worktrees` stays ignored |
| Root index | Graph index of workspace root excludes POC code | POC worktree indexed separately under alias `crewai-sdlc-poc` |

## Appendix A — Component-to-source map

```text
.worktrees/crewai-sdlc-poc/crewai_sdlc_poc/
├── pyproject.toml                     # package metadata, deps, pytest/ruff config
├── Dockerfile.validation              # validation container image
├── build-validation-image.ps1         # local image build helper
├── pytest.ini                         # e2e/live_crewai markers; default excludes e2e
├── docs/
│   ├── execution-report.md            # verification evidence & verdict
│   ├── poc-operator-user-journey.md   # operator-focused architecture & runbook
│   ├── plans/                         # E2E / video / caption design plans
│   └── release-and-observability-langfuse-crewai.md
├── src/crewai_sdlc_poc/
│   ├── cli.py                         # CLI composition root & report output
│   ├── agents.py                      # 5 CrewAI agents
│   ├── tasks.py                       # 6 tasks + Pydantic output models
│   ├── state.py                       # WorkflowState + guarded transitions
│   ├── storage.py                     # atomic JSON persistence
│   ├── llm.py                         # OpenCode Console Go LLM factory
│   ├── reporting.py                   # command evidence + test report
│   ├── tracing.py                     # Langfuse + CrewAI instrumentation
│   ├── smoke_tracing.py               # provider-free trace smoke test
│   ├── live_verification.py           # live test opt-in guard
│   ├── flows/sdlc_flow.py             # CrewAI Flow orchestration
│   ├── crews/sdlc_crews.py            # StageRunner + CrewStageRunner
│   ├── policies/{retry,review}_policy.py
│   ├── tools/{approval,command,file,sandbox}_tools.py
│   └── generated_todo_app/{main,fallback}.py
├── tests/                             # unit/flow + subprocess e2e tests
└── reports/                           # committed verification JSON evidence

Root workspace (jeff-gitcode/crewai-demo, master):
├── README.md, AGENTS.md, CLAUDE.md
├── docs/                              # methodology, architecture, plans, this file
├── .github/skills/jeff-*/             # 11 project SDLC skills
├── .github/external-skills/anthropic/ # 19 external Anthropic skills
├── .claude/skills/gitnexus-*/         # 6 GitNexus workflow skills
└── tools/                             # external skill reference catalogs
```

## Appendix B — GitNexus exploration evidence

**Workspace index (`crewai-demo`, commit `37604f7`):** 4,715 nodes, 7,509 edges, 107 clusters, 266 flows; 395 files. Graph label distribution: `Section` 2,582, `Function` 553, `File` 395, `Variable` 314, `Process` 266, `Method` 248, `Folder` 102, `Community` 102, `Property` 101, `Class` 27, `Const` 25. The root graph is dominated by Markdown/docs, `.github` skills, and `tools/` catalogs; queries for `crewai_sdlc_poc` returned 0 files because `.worktrees/` is ignored.

**POC worktree index (`crewai-sdlc-poc`, alias registered separately):** 1,260 nodes, 2,575 edges, 62 clusters, 83 flows. Key clusters: `Flows` (30 symbols, cohesion 0.913), `Crews` (13, 0.900), `Policies` (12, 0.897), `Tools` (12, 0.917), `Crewai_sdlc_poc` (11, 0.800), `Scripts` (11, 1.000), `E2e` (7, 1.000), plus test clusters. Example execution flows: `Main → Flush_langfuse` (7 steps), `Main → Workflow_dir` (6), `Main → _raise_stage_failed` (6), `Main → Kickoff` (6), `Review_decision → _value` (5), `_repair → _workspace_and_path` (5), `Remediation_stage → Workflow_dir` (5), per-stage `*_stage → Workflow_dir` (5), `* → _single_task_crew` (4).

**Queried symbols (graph context):** `SDLCFlow` (class, `flows/sdlc_flow.py` lines 238–573; imported by `cli.py`, `smoke_tracing.py`, `tests/test_cli.py`, `tests/test_flow.py`), `CrewStageRunner` (class, `crews/sdlc_crews.py` lines 58–135), `apply_approval` (`tools/approval_tools.py` lines 70–122; called by `cli.main` and tests), `run_in_sandbox` (`tools/sandbox_tools.py` lines 165–329; called by `run_allowlisted_command` and tools tests).
