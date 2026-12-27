# CrewAI SDLC User Guide

This guide explains how to install and use the reusable CrewAI SDLC core in
[`packages/crewai_sdlc/`](../packages/crewai_sdlc/) to run an objective-driven software
delivery workflow: requirements → architecture → human approval → implementation → QA →
validation/repair → review → final approval → completion.

The core is deterministic where it matters: agents produce structured stage outputs, while
the Flow, validators, command exit codes, review policy, state machine, and human gates make
every pass/fail and transition decision.

## 1. What you need

| Requirement | Notes |
|---|---|
| Python 3.10+ | Package metadata requires `>=3.10`; validation image uses Python 3.13 |
| pip or uv | For installing the package and dev extras |
| Provider credential + `MODEL` | Required for a real LLM run; not required for the deterministic tests |
| Docker (optional) | Preferred for the validation sandbox; host execution needs explicit opt-in |
| Langfuse (optional) | Tracing only; workflow runs untraced without it |
| FastAPI/pytest/Ruff/uvicorn | Needed for the generated app checks (installed by the FastAPI profile's validation image) |

## 2. Install and verify

From the repository root:

```sh
cd packages/crewai_sdlc
python -m pip install -e ".[dev]"
```

Or install it as a tool with uv:

```sh
uv tool install ./packages/crewai_sdlc
```

Verify the CLI entry point and tests:

```sh
crewai-sdlc --help
# equivalent module invocation:
python -m crewai_sdlc_poc.cli --help

uv run --extra dev pytest -q
uv run --extra dev pytest -m e2e -v
uv run --extra dev ruff check src tests
```

The distribution name is `crewai-sdlc-poc`, the import package is `crewai_sdlc_poc`, and
the console command is `crewai-sdlc`.

## 3. Configure the model and credentials

The built-in LLM factory targets OpenCode Console Go. Copy the example environment file and
edit it locally:

```sh
cp .env.example .env
# Set MODEL and OPENCODE_API_KEY (the POC's LLM factory).
```

Export the values into the current shell (the CLI reads process environment variables):

```sh
set -a; . ./.env; set +a
```

Defaults and important variables:

| Variable | Purpose |
|---|---|
| `MODEL` | Model name; default for the OpenCode factory is `deepseek-v4.1-flash` |
| `OPENCODE_API_KEY` | Enables the built-in OpenCode Console Go LLM factory |
| `CREWAI_VALIDATION_DOCKER_IMAGE` | Validation image name; default `crewai-sdlc-validation:local` |
| `ALLOW_HOST_SANDBOX_TESTS` | Set `true` to allow host command execution only when Docker is unavailable |
| `SDLC_PROFILE` | Default project profile name (see Profiles) |
| `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` | Enable optional Langfuse tracing |

Never commit `.env` or real credentials. The deterministic test suite and fake-runner
journeys need no provider credentials.

If you do not use OpenCode, pass your own CrewAI `LLM` into `CrewStageRunner(llm=...)` or
replace the factory in `src/crewai_sdlc_poc/llm.py`.

## 4. Quickstart: run one objective

From a project directory (state is stored relative to the current working directory unless
you pass `--state-root`):

```sh
crewai-sdlc start \
  --objective "Build a FastAPI Todo REST API with GET/POST /todos, GET/PUT/DELETE /todos/{id}, 404 for unknown ids, and 422 for invalid payloads" \
  --state-root .sdlc-runs
```

The CLI prints a JSON report containing `workflow_id`, `stage`, `status`, approvals,
artifacts, `test_results`, and `review_result`. The first kickoff runs requirements and
architecture/design, then pauses at **Gate 1**:

```text
status = waiting_architecture_approval
stage  = architecture
```

Inspect the generated artifacts before approving:

```sh
WORKFLOW_ID=<workflow-id-from-the-json-report>
ls .sdlc-runs/$WORKFLOW_ID
cat .sdlc-runs/$WORKFLOW_ID/requirements.md
cat .sdlc-runs/$WORKFLOW_ID/design.md
```

### Gate 1 — architecture approval

Approve and continue:

```sh
crewai-sdlc approve --workflow-id $WORKFLOW_ID --kind architecture --action APPROVE
crewai-sdlc resume --workflow-id $WORKFLOW_ID
```

Or reject with feedback; the workflow records the decision and requeues the architecture
stage for revision:

```sh
crewai-sdlc reject --workflow-id $WORKFLOW_ID --kind architecture \
  --feedback "Add a category field and define 409 for duplicate names"
crewai-sdlc resume --workflow-id $WORKFLOW_ID
```

`resume` runs implementation, QA test generation, and the remediation loop: real
validation checks run in the Docker-first sandbox (or host opt-in), failures trigger bounded
repair with real evidence (maximum 3 attempts), and blocking review findings loop back to
repair. The flow then pauses at **Gate 2**:

```text
status = waiting_final_approval
stage  = review
```

Inspect persisted state and generated files:

```sh
crewai-sdlc status --workflow-id $WORKFLOW_ID
ls .sdlc-runs/$WORKFLOW_ID/app
```

### Gate 2 — final approval

```sh
crewai-sdlc approve --workflow-id $WORKFLOW_ID --kind final --action APPROVE
crewai-sdlc resume --workflow-id $WORKFLOW_ID
```

The final `resume` verifies all completion conditions and marks the workflow `completed`.
`status` and `resume` work from a fresh process because state lives in
`.sdlc-runs/$WORKFLOW_ID/workflow.json`.

## 5. Using the SDLC for general-purpose objectives

The Flow is objective-driven; the five roles (Product Owner, Software Architect, Backend
Developer, QA Engineer, Code Reviewer), gates, repair budget, review policy, state, and
evidence are generic. The built-in `fastapi` profile shapes generation and validation; you
can point it at any small FastAPI service or feature by changing the objective.

Write concrete objectives: state the domain, endpoints or behaviors, validation rules,
error semantics, and acceptance criteria.

Example objectives:

```text
Build a FastAPI inventory API with /items CRUD, 404 for unknown ids, 422 for invalid
payloads, and an OpenAPI readiness probe.
```

```text
Add PATCH /todos/{id} with an optional priority field (low, medium, high); reject blank
titles, unknown fields, and invalid priority values with 422.
```

### What is general today vs. FastAPI-shaped

- **General today:** objective handling, agent roles, stage sequencing, approval/rejection
  gates, bounded repair, review policy, sandboxed command validation, atomic resume state,
  command evidence, and optional Langfuse tracing.
- **FastAPI-shaped today:** the built-in profile prompts the agents for a Python FastAPI app
  with `main.py` exporting `app` and `GET /openapi.json` returning 200; validation runs
  `compileall`, `ruff`, and `pytest` inside the generated `app/` directory.
- **For another stack:** create a profile that overrides tasks, design validation, checks,
  readiness probe, allowlist, and app directory (see Profiles below).
- **Output location:** generated files are written under `.sdlc-runs/<workflow-id>/app/`
  (or the profile's `app_directory`), not directly into an existing repository tree yet.

## 6. CLI reference

Common flags for workflow commands:

- `--state-root PATH` — root directory for workflow state (default `.sdlc-runs`)
- `--profile NAME` — profile name; also selectable via `SDLC_PROFILE` or `.sdlc.toml`
- `--reports-dir PATH` — evidence directory (default `crewai_sdlc_poc/reports`)

| Command | Required flags | Behaviour |
|---|---|---|
| `start` | `--objective TEXT` | Create workflow + `objective.txt`, then run until a gate/failure/completion |
| `resume` | `--workflow-id ID` | Reload persisted state and continue |
| `status` | `--workflow-id ID` | Print the persisted workflow report |
| `approve` | `--workflow-id ID`, `--kind architecture\|final`, `--action APPROVE\|REJECT` | Record a gate decision (`--feedback` for rejection) |
| `reject` | `--workflow-id ID`, `--kind architecture\|final` | Rejection shortcut with optional `--feedback` |
| `approve-architecture` / `approve-final` | `--workflow-id ID` | Approval shortcuts |
| `reject-architecture` / `reject-final` | `--workflow-id ID` | Rejection shortcuts |
| `test-report` | — | Run pytest/Ruff/compileall and write `test-report.json` (no `--profile`) |

### Exit codes

| Code | Meaning |
|---|---|
| `0` | Normal command/pause or completed workflow; successful `test-report` |
| `1` | Workflow status `failed`, or `test-report` checks failed |
| `2` | Validation/config error: missing workflow, invalid gate/status, invalid approval, unknown profile |

### JSON report

Commands that load a workflow print a JSON report with:

```json
{
  "workflow_id": "...",
  "stage": "architecture",
  "status": "waiting_architecture_approval",
  "requirements_approval": "approved",
  "architecture_approval": "pending",
  "final_approval": "pending",
  "error": null,
  "artifacts": {"objective": "objective.txt", "requirements": "requirements.md", "design": "design.md"},
  "implementation_artifacts": {},
  "test_artifacts": {},
  "test_results": {},
  "review_result": {}
}
```

## 7. Workflow stages, gates, and artifacts

```text
Objective
  -> requirements.md               (Product Owner; requirements auto-approved)
  -> design.md                     (Software Architect)
  -> HUMAN GATE 1: architecture    (waiting_architecture_approval)
  -> app/main.py + app/test_*.py   (Backend Developer, then QA Engineer)
  -> remediation: compileall / ruff / pytest / readiness
       -> bounded repair (max 3) on failure evidence
       -> code review; blocking findings return to repair
  -> HUMAN GATE 2: final           (waiting_final_approval)
  -> completion checks -> COMPLETED
```

### State and artifacts layout

```text
.sdlc-runs/<workflow-id>/
├── objective.txt
├── requirements.md
├── design.md
├── app/                      # profile app_directory; generated implementation + tests
│   ├── main.py
│   ├── test_*.py
│   └── test_readiness.py     # fixed orchestrator probe (fastapi profile)
└── workflow.json             # atomic canonical state
```

`artifact_paths` keys: `objective`, `requirements`, `design`, `implementation:<path>`,
`tests:<path>`.

Completion requires: approved requirements, architecture, and final decisions; generated
implementation; passing tests; passing readiness; a recorded review with no blocking
findings.

## 8. Profiles

Stack-specific behavior lives in a project profile; the generic Flow/state/gates remain
shared.

### Profile selection order

1. `--profile <name>` on the CLI
2. `SDLC_PROFILE` environment variable
3. `profile = "<name>"` in `.sdlc.toml` in the current project root
4. default: `fastapi`

Example `.sdlc.toml`:

```toml
profile = "fastapi"
```

### Built-in `fastapi` profile

| Area | Behaviour |
|---|---|
| `app_directory` | `app` |
| Tasks/prompts | FastAPI REST API generation, QA pytest generation, repair, review |
| Design validation | Identifier paths (`{...}`) declare 404; POST/PUT declare 422; success status must be 2xx |
| Validation checks | `python -m compileall -q .` (120s), `ruff check --extend-ignore EXE002 .` (120s), `pytest -q` (300s), `pytest -q test_readiness.py` (120s) |
| Readiness probe | Fixed `test_readiness.py`: imports `main:app`, `GET /openapi.json` must return 200 |
| Allowlist | `python`/`py` only `-m compileall|pytest|ruff`; `pytest`; `ruff check|format`; `uvicorn`; `git status|--version|diff` |

### Custom profile

Subclass `FastAPIProfile` (or implement the `ProjectProfile` protocol) and register it:

```python
from pathlib import Path

from crewai_sdlc_poc.profiles import FastAPIProfile, register_profile


class MyServiceProfile(FastAPIProfile):
    name = "my-service"
    app_directory = "service"

    def validation_checks(self):
        return (
            ("syntax", ["python", "-m", "compileall", "-q", "."], 120.0),
            ("tests", ["python", "-m", "pytest", "-q"], 300.0),
        )

    def allowed_commands(self):
        return ("python", "pytest")

    def write_readiness_probe(self, app_directory: Path) -> Path | None:
        return None


register_profile(MyServiceProfile())
```

Run with `--profile my-service`, `SDLC_PROFILE=my-service`, or `.sdlc.toml`. Custom
profiles are registered in-process today: either add the profile under
`src/crewai_sdlc_poc/profiles/` and register it in `profiles/__init__.py`, or use a small
Python wrapper that imports/registers your profile and calls
`crewai_sdlc_poc.cli.main([...])`. Loading profile modules through `--profile-module` or
Python entry points is a planned extension.

Profile contract:

```python
class ProjectProfile(Protocol):
    name: str
    app_directory: str

    def build_tasks(self, agents) -> StageTasks: ...
    def validate_design(self, output) -> list[str]: ...
    def validation_checks(self) -> tuple[CheckSpec, ...]: ...
    def allowed_commands(self) -> tuple[str, ...]: ...
    def write_readiness_probe(self, app_directory: Path) -> Path | None: ...
```

`CheckSpec` is `(name, argv, timeout_seconds)`.

## 9. Validation, repair, and escalation rules

- Checks run in the profile's `app_directory` with `cwd` and `workspace_root` set there.
- Each check records name, command, exit code, stdout, stderr, duration, timestamp, and
  passed flag in `test_results.checks`.
- Exit codes `125`, `126`, `127` (not timed out) are **tool failures** → workflow fails with
  `error_details.status = "TOOL_FAILURE"`; repair is not attempted.
- Other failures (including timeout exit `124`) are generated-code failures → repair using
  formatted failure evidence, up to `MAX_REPAIR_ATTEMPTS = 3`.
- Review severities `critical`, `blocking`, and `blocker` normalize to blocking; blocking
  findings trigger repair with finding evidence.
- Exhausting the repair budget sets `error_details.status = "HUMAN_INTERVENTION_REQUIRED"`
  with stage, retry count, and evidence.
- Rejection feedback is stored in `error_details`, included in the next architecture design
  input / remediation evidence / review input / repair evidence, and consumed only after a
  revision kickoff uses it.
- Unexpected stage exceptions are recorded as `FAILED` and re-raised.

## 10. Sandbox and validation image

Build the validation image (from the package directory):

```sh
docker build -f Dockerfile.validation -t crewai-sdlc-validation:local .
```

On Windows, `build-validation-image.ps1` builds the same local image. Override the image
with `CREWAI_VALIDATION_DOCKER_IMAGE`.

When Docker is available, commands run with `--network none`, CPU/memory/PID limits, a
bind-mounted workspace, and no environment passthrough. When Docker is unavailable, host
execution is blocked unless `ALLOW_HOST_SANDBOX_TESTS=true`; in that mode secret-looking
environment variables are scrubbed by name and pattern.

File tools refuse paths that escape the workspace root. Validation commands are filtered by
the profile allowlist and per-executable subcommand rules.

## 11. Tracing with Langfuse (optional)

Set the Langfuse variables locally:

```sh
LANGFUSE_PUBLIC_KEY=...
LANGFUSE_SECRET_KEY=...
LANGFUSE_BASE_URL=http://localhost:3000
LANGFUSE_TRACING_ENVIRONMENT=local
```

The CLI wraps the kickoff in a span named `crewai-sdlc-run`, attaches only `workflow_id`
and `environment` as metadata, instruments CrewAI once per process, and flushes quietly
(tracing failures never change workflow outcomes). Verify a provider-free trace end to end:

```sh
python -m crewai_sdlc_poc.smoke_tracing
```

Without Langfuse credentials the workflow runs untraced.

## 12. Working with an existing project

1. Install the package (`pip install -e "packages/crewai_sdlc[dev]"` or `uv tool install`).
2. Create `.sdlc.toml` in the target project root with the desired profile (or rely on the
   `SDLC_PROFILE` env var).
3. Choose a state root, e.g. `--state-root .sdlc-runs`.
4. Run `crewai-sdlc start --objective "..."`; review artifacts and approve/reject at the two
   gates.
5. Use `crewai-sdlc status` / `resume` from any fresh process; state is persisted on disk.
6. For a non-FastAPI stack, implement/register a profile that supplies the task prompts,
   design validator, validation checks, readiness probe, allowlist, and app directory.

Current limitation: generated files are written to the workflow workspace
(`.sdlc-runs/<id>/app/`), not directly into an existing repository tree; copying or
integrating them back is manual until a `repo-patch` output mode is added.

## 13. Testing and evidence

```sh
# Unit/flow suite (deterministic fakes, no credentials)
uv run --extra dev pytest -q

# Subprocess CLI E2E with real state, validation commands, and API smoke
uv run --extra dev pytest -m e2e -v

# Lint
uv run --extra dev ruff check src tests

# Write test-report.json and cli-command-evidence.json
crewai-sdlc test-report --workflow-id <id>
```

Live CrewAI tests are opt-in: set `CREWAI_LIVE_TEST=true`, `MODEL`, and a provider
credential before running tests marked `live_crewai`.

## 14. Troubleshooting

| Symptom | Likely cause / fix |
|---|---|
| `crewai-sdlc: command not found` | Install the package, or activate the venv / add `.venv/bin` to PATH; use `python -m crewai_sdlc_poc.cli` |
| Tool failure `125/126/127` | Docker missing or validation image not built; build `crewai-sdlc-validation:local`, check the allowlist, or set `ALLOW_HOST_SANDBOX_TESTS=true` when Docker is unavailable |
| `docker: error getting credentials` / image not found | Build the `crewai-sdlc-validation:local` image locally, or use the host opt-in in test environments |
| Exit `2` | Invalid workflow ID/path, wrong gate/status for approve/reject, blank rejection feedback, or unknown profile |
| LLM provider error / no output | Set `MODEL` and `OPENCODE_API_KEY` (or inject/adapt the LLM factory); the deterministic tests need no credentials |
| Lint/readiness loop or escalation | Inspect `test_results.checks` in the JSON report/workflow state; check the profile's checks and generated files; increase/adapt repair prompts or checks |
| Workflow appears stuck | Run `status --workflow-id <id>`; if `waiting_architecture_approval` or `waiting_final_approval`, approve or reject the gate, then `resume` |
| Tests pick Docker unexpectedly on WSL/Linux | Ensure the test PATH excludes directories containing a `docker` binary; E2E fixtures already filter these |
| Unknown profile error | Use `fastapi`, set a registered custom profile, or fix `.sdlc.toml`/`SDLC_PROFILE` |

## 15. Related docs

- [Reusable package README](../packages/crewai_sdlc/README.md)
- [Install and setup prompt](prompts/crewai-sdlc-setup-prompt.md)
- [Architecture and detailed design](architecture.md)
- [POC discovery](discovery/crewai-sdlc-poc-discovery.md)
- [Current-state spec](specs/crewai-sdlc-poc-current-state.md)
- [Demo guide](demo/crewai-sdlc-poc-demo.md)
