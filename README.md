# CrewAI Demo and SDLC Automation

A repository for experimenting with a CrewAI AI-Native SDLC proof of concept, a runnable FastAPI Todo API demo, Copilot custom skills, repository discovery, specifications, implementation planning, testing, CI/CD, security review, infrastructure, observability, and GitHub Projects.

- [GitHub repository](https://github.com/jeff-gitcode/crewai-demo)
- [GitHub Kanban project](https://github.com/users/jeff-gitcode/projects/2)
- [Documentation](docs/)
- [Runnable Todo API demo](demo/)
- [Jeff project skills](.github/skills/)
- [External project skills](.github/external-skills/)

## Clone

```sh
git clone https://github.com/jeff-gitcode/crewai-demo.git
cd crewai-demo
```

The external skill catalogs under `tools/` are optional reference sources. They are not required to run the Todo API demo or the CrewAI SDLC POC tests.

## Application

`demo/` contains `crewai-sdlc-demo-todo-api`, a small Python 3.10+ FastAPI Todo service backed by an in-memory, thread-safe store. It mirrors the endpoint contract of the deterministic Todo app produced by the CrewAI SDLC POC.

### Requirements

- Python 3.10+
- [uv](https://docs.astral.sh/uv/)
- Docker, optional (for the POC validation sandbox)

Install dependencies and start the demo API:

```sh
cd demo
uv run uvicorn app.main:app \
  --host 127.0.0.1 \
  --port 18080 \
  --workers 1
```

Open [http://127.0.0.1:18080/docs](http://127.0.0.1:18080/docs) for interactive OpenAPI documentation.

![Demo Swagger UI](docs/media/demo-swagger-ui.png)

*Demo Swagger UI at `http://127.0.0.1:18080/docs` — see [Screenshots and tooling](#screenshots-and-tooling) for Langfuse, Allure, and the recorded CrewAI journey.*

The demo does not require credentials, network access, or an LLM. It is a local POC: there is no authentication, no persistent storage, and no production deployment. Todos are lost when the process restarts; use one worker because the store is process-local.

## CrewAI

The CrewAI AI-Native SDLC POC lives in the git-ignored worktree `.worktrees/crewai-sdlc-poc/crewai_sdlc_poc` on branch `feature/langfuse-local`. It is a Python package (`crewai-sdlc-poc` 0.1.0) built with `crewai==1.15.54`, Pydantic 2, FastAPI, Langfuse, OpenInference instrumentation, and OpenTelemetry.

The reusable core is now extracted at [`packages/crewai_sdlc/`](packages/crewai_sdlc/) with a `crewai-sdlc` console entry point and a `ProjectProfile` boundary: the generic Flow/state/eval engine is shared, while the built-in `fastapi` profile owns prompts, design validation, validation checks, readiness probe, allowlist, and app directory. Select a profile with `--profile <name>`, `SDLC_PROFILE`, or `.sdlc.toml`; see [`packages/crewai_sdlc/README.md`](packages/crewai_sdlc/README.md) for custom profiles.

Set up the POC package from the worktree root:

```sh
cd .worktrees/crewai-sdlc-poc
python -m pip install -e "crewai_sdlc_poc[dev]"
python -m crewai_sdlc_poc.cli --help
```

Start a workflow:

```sh
cd .worktrees/crewai-sdlc-poc/crewai_sdlc_poc
python -m crewai_sdlc_poc.cli start --objective "Build a FastAPI Todo REST API"
```

This repository is provider-neutral and credential-safe. A real LLM run requires a provider credential and model configuration; copy `.env.example` to `.env`, set `MODEL` and the matching provider key (for the POC's OpenCode Console Go factory, `OPENCODE_API_KEY`; the default model is `deepseek-v4.1-flash`), and keep `.env` local and ignored by Git. The demo folder and the deterministic POC test suites do not require credentials.

### CrewAI SDLC flow alternative

The POC uses a Flow-first architecture that mirrors the SDLC orchestrator's stage, approval, checkpoint, and review decisions:

```text
Objective
  -> requirements.md
  -> design.md
  -> HUMAN GATE 1: architecture approval
  -> app/main.py + app/test_*.py
  -> compileall / ruff / pytest / readiness probe
  -> bounded repair (max 3 attempts) + code review
  -> HUMAN GATE 2: final approval
  -> completed workflow (workflow.json + approval evidence)
```

- **Flow-first:** stage transitions, routers, gates, and persistence live in `flows/sdlc_flow.py`, not in agent conversations.
- **Explicit upstream inputs:** each stage receives artifact text through kickoff inputs, never stale CrewAI `context`.
- **Deterministic decisions:** agents propose; validators, command exit codes, review policy, and state guards decide.
- **Resumable state:** `.sdlc-runs/<workflow-id>/workflow.json` is the source of truth; every CLI command loads it from disk.
- **Optional tracing:** Langfuse spans (`crewai-sdlc-run`) wrap the kickoff without changing approval or retry behavior.

Approve and resume a paused workflow:

```sh
python -m crewai_sdlc_poc.cli status --workflow-id <id>
python -m crewai_sdlc_poc.cli approve --workflow-id <id> --kind architecture --action APPROVE
python -m crewai_sdlc_poc.cli resume --workflow-id <id>
python -m crewai_sdlc_poc.cli approve --workflow-id <id> --kind final --action APPROVE
python -m crewai_sdlc_poc.cli resume --workflow-id <id>
```

Rejections preserve feedback, requeue the architecture or review stage for revision, and never advance or complete the workflow. Architecture and detailed design are in [`docs/architecture.md`](docs/architecture.md); discovery and SDLC artifacts are under [`docs/discovery/`](docs/discovery/), [`docs/specs/`](docs/specs/), [`docs/plans/`](docs/plans/), and [`docs/sdlc/`](docs/sdlc/).

### Using the CrewAI SDLC for general-purpose objectives

The Flow is objective-driven: the five roles (Product Owner, Software Architect, Backend
Developer, QA Engineer, Code Reviewer), stage validators, approval gates, bounded repair,
review policy, and resumable state are generic. You can point it at any small FastAPI
service or feature — not just the Todo demo — by changing the objective.

Concrete objectives work best. State the domain, the endpoints or behaviors, the validation
rules, and the error semantics, for example:

```text
Build a FastAPI inventory API with /items CRUD, 404 for unknown ids, 422 for invalid payloads,
and an OpenAPI readiness probe.
```

or a change to an existing generated API:

```text
Add PATCH /todos/{id} with an optional priority field (low, medium, high); reject blank
titles, unknown fields, and invalid priority values with 422.
```

#### Run one objective end to end

From the POC worktree (`cd .worktrees/crewai-sdlc-poc/crewai_sdlc_poc`):

```sh
# 1. Configure the model and provider credential locally (never commit .env).
cp .env.example .env
# Edit .env: set MODEL and OPENCODE_API_KEY (the POC's OpenCode Console Go factory).
set -a; . ./.env; set +a   # export the local values into this shell

# 2. Start a workflow for any objective. The CLI prints a JSON report with workflow_id.
python -m crewai_sdlc_poc.cli start \
  --objective "Build a FastAPI inventory API with /items CRUD and 404/422 semantics" \
  --state-root .sdlc-runs
```

The first kickoff runs requirements and architecture/design, then pauses at the first
human gate. Review the artifacts before deciding:

```sh
WORKFLOW_ID=<workflow-id-from-the-json-report>
ls .sdlc-runs/$WORKFLOW_ID
cat .sdlc-runs/$WORKFLOW_ID/requirements.md
cat .sdlc-runs/$WORKFLOW_ID/design.md
```

**Gate 1 — architecture approval.** Approve to continue, or reject with feedback to
requeue the architecture stage for revision:

```sh
# Approve and continue
python -m crewai_sdlc_poc.cli approve --workflow-id $WORKFLOW_ID --kind architecture --action APPROVE
python -m crewai_sdlc_poc.cli resume --workflow-id $WORKFLOW_ID

# Or reject with feedback; feedback is preserved and used on the next design kickoff
python -m crewai_sdlc_poc.cli reject --workflow-id $WORKFLOW_ID --kind architecture \
  --feedback "Add an item category field and define 409 for duplicate names"
python -m crewai_sdlc_poc.cli resume --workflow-id $WORKFLOW_ID
```

`resume` runs implementation, QA test generation, and the remediation loop: real
`compileall`, Ruff, pytest, and readiness checks run in the Docker-first sandbox (or the
explicit host opt-in), failures trigger bounded repair with real evidence (max 3 attempts),
and blocking review findings loop back to repair. Inspect the result and proceed:

```sh
# Read persisted state, test_results, review_result, and artifact paths
python -m crewai_sdlc_poc.cli status --workflow-id $WORKFLOW_ID
ls .sdlc-runs/$WORKFLOW_ID/app
```

**Gate 2 — final approval.** Approve to complete, or reject with feedback to return to
remediation/review:

```sh
python -m crewai_sdlc_poc.cli approve --workflow-id $WORKFLOW_ID --kind final --action APPROVE
python -m crewai_sdlc_poc.cli resume --workflow-id $WORKFLOW_ID
```

The final `resume` verifies every completion condition and marks the workflow `completed`.
`status` and `resume` work from a fresh process because state lives in
`.sdlc-runs/$WORKFLOW_ID/workflow.json`. Use `python -m crewai_sdlc_poc.cli test-report`
to run pytest/Ruff/compileall and write execution evidence, and configure `LANGFUSE_*`
variables to trace runs as `crewai-sdlc-run` in Langfuse.

#### What is general today vs. what to adapt

- **General today:** objective handling, agent roles, stage sequencing, approval/rejection
  gates, bounded repair, review policy, sandboxed command validation, atomic resume state,
  command evidence, and optional Langfuse tracing.
- **FastAPI-shaped today:** the generation prompts and readiness probe target a Python
  FastAPI app with `main.py` exporting `app` and `GET /openapi.json` returning 200;
  validation runs `compileall`, `ruff`, and `pytest` inside the generated `app/` directory.
- **To use another stack or workflow shape:** adapt the task prompts/output models in
  `tasks.py`, design validation and readiness probe in `flows/sdlc_flow.py`, command
  allowlist in `tools/command_tools.py`, and the validation toolchain in
  `Dockerfile.validation` — while keeping the Flow, state machine, gates, and policies
  deterministic. For alternate integrations, implement the `StageRunner` protocol and
  inject a `runner_factory`.

### API

The demo API (`demo/app/main.py`) exposes:

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/health` | Process health |
| `POST` | `/todos` | Create a Todo |
| `GET` | `/todos` | List Todos |
| `GET` | `/todos/{id}` | Get a Todo |
| `PUT` | `/todos/{id}` | Replace a Todo |
| `DELETE` | `/todos/{id}` | Delete a Todo |

Example:

```sh
curl -X POST http://127.0.0.1:18080/todos \
  -H 'Content-Type: application/json' \
  -d '{"title":"Write documentation","completed":false}'
```

The API:

- rejects unknown, blank, null, invalid, or out-of-range field values
- uses strict booleans and string validation
- returns `404` for missing Todos
- includes an `X-Request-ID` response header
- emits JSON request and lifecycle logs without request bodies or URLs

The demo mirrors the POC's deterministic Todo fallback contract (`GET`/`POST /todos`, `GET`/`PUT`/`DELETE /todos/{id}`). `/health`, `X-Request-ID` logging, and explicit blank-title rejection are documented demo additions.

## Screenshots and tooling

The UI, dashboard, and tooling surfaces used to run and verify the SDLC:

| Surface | Screenshot | How to open / reproduce |
|---|---|---|
| Demo Swagger UI | `docs/media/demo-swagger-ui.png` | `cd demo && uv run uvicorn app.main:app --port 18080`, open `/docs` |
| Langfuse project dashboard | `docs/media/langfuse-dashboard.png` | Local Langfuse at `http://localhost:3000` → project `CrewAI Demo` |
| Langfuse traces | `docs/media/langfuse-traces.png` | Project `Tracing` view after a traced run or `python -m crewai_sdlc_poc.smoke_tracing` |
| Allure report | `docs/media/allure-report.png` | `cd .worktrees/crewai-sdlc-poc && npm run report:allure`, open `allure-report/` |
| Recorded CrewAI journey | `docs/media/crewai-sdlc-journey.gif` | `npm run test:e2e:live` in the worktree; latest run is copied to `docs/media/` |

![Demo Swagger UI](docs/media/demo-swagger-ui.png)

*Demo Swagger UI — the runnable Todo API exposed by `demo/`.*

![Langfuse project dashboard](docs/media/langfuse-dashboard.png)

*Langfuse project dashboard for `CrewAI Demo` (local Langfuse v4).*

![Langfuse traces](docs/media/langfuse-traces.png)

*Langfuse traces view — observations recorded in the `CrewAI Demo` project.*

![Allure report](docs/media/allure-report.png)

*Allure report from the recorded live CrewAI SDLC journey.*

![CrewAI SDLC journey](docs/media/crewai-sdlc-journey.gif)

*Recorded end-to-end CrewAI SDLC journey (preview GIF).*

## Verify

Run the demo checks:

```sh
cd demo
uv run --with pytest --with httpx pytest -q
uv run --with ruff ruff check .
```

Expected: 21 tests passed and a clean Ruff result.

Run the POC checks from the worktree root:

```sh
cd .worktrees/crewai-sdlc-poc
python -m pytest -v
python -m ruff check crewai_sdlc_poc/src crewai_sdlc_poc/tests
python -m pytest -m e2e -v
```

The host suite uses deterministic fakes for unit and flow tests. The subprocess E2E layer drives the real CLI, real persisted state, real validation commands, and a real API smoke test while keeping the LLM agents deterministic.

### Browser / journey E2E

The worktree also contains an agent-driven E2E journey for the live CrewAI Flow (`tests/crewai-sdlc-journey.e2e.ts`):

```sh
cd .worktrees/crewai-sdlc-poc
npm ci
npm run test:e2e        # deterministic journeys; excludes live_sdlc
npm run test:e2e:live   # real CrewAI LLM journey with video and Allure
npm run report:allure
```

The live journey requires a real provider credential and `MODEL` configuration, runs the generated Todo API and Swagger UI, and records video/captions and Allure attachments. The Python `live_crewai` marker remains opt-in via `CREWAI_LIVE_TEST=true`, `MODEL`, and a provider credential.

## Container

The POC builds a validation image used by its Docker-first command sandbox:

```sh
cd .worktrees/crewai-sdlc-poc/crewai_sdlc_poc
docker build -f Dockerfile.validation -t crewai-sdlc-validation:local .
```

The image is based on `python:3.13-slim` and contains FastAPI, httpx, pytest, Ruff, uvicorn, CrewAI, and tracing dependencies. Set `CREWAI_VALIDATION_DOCKER_IMAGE` to select a different image. The sandbox runs with `--network none`, CPU/memory/PID limits, a bind-mounted workspace, and no environment passthrough. Host execution is blocked unless `ALLOW_HOST_SANDBOX_TESTS=true` and Docker is unavailable; secret-looking environment variables are scrubbed in that mode.

## Repository Layout

| Path | Purpose |
|---|---|
| `demo/` | Runnable FastAPI Todo API demo (`app/`, `tests/`, `README.md`, `pyproject.toml`, `uv.lock`) |
| `docs/` | Architecture, discovery, specs, plans, SDLC checkpoint/review, demo guide, and methodology docs |
| `packages/crewai_sdlc/` | Reusable CrewAI SDLC core package with `ProjectProfile` boundary and `crewai-sdlc` CLI |
| `.github/skills/` | Repository-owned Jeff skills (11 skills) |
| `.github/external-skills/` | Vendored Anthropic Agent Skills examples |
| `.claude/skills/` | GitNexus workflow skills |
| `tools/` | External skill catalog reference sources |
| `.worktrees/crewai-sdlc-poc/` | Git-ignored CrewAI SDLC POC worktree on `feature/langfuse-local` |
| `AGENTS.md`, `CLAUDE.md` | GitNexus operating instructions and repository context |
| `.gitnexus/` | Local code-intelligence index (ignored) |

## GitHub Kanban

The project is connected to [GitHub Project #2](https://github.com/users/jeff-gitcode/projects/2).

- Board view: **Kanban**
- Backlog: `Backlog`
- Ready: `Ready`
- Active: `In progress`
- Review: `In review`
- Complete: `Done`
- Planning fields: `Priority`, `Size`, `Estimate`, `Start date`, `Target date`

The current root tree does not include GitHub Actions workflow files; the Kanban board is maintained manually, and `jeff-project-generator-skill` / `jeff-sdd-ticket-skill` define how items are prepared.

## SDLC Skills

Use `jeff-sdlc-orchestrator-skill` to run one approved stage at a time:

| Stage | Skill | Result |
|---|---|---|
| Discover | `jeff-explore-code-skill` | Entry points, call chain, dependencies, affected files, evidence |
| Specify | `jeff-explore-code-skill` | Current/target specs, gap analysis, acceptance criteria |
| Plan | `jeff-explore-code-skill` | Implementation plan, task breakdown, migration, rollback |
| Backlog | `jeff-sdd-ticket-skill` + `jeff-project-generator-skill` | SDD issue and Kanban item |
| Implement | `jeff-feature-implementation-skill` | Test-first application changes |
| Test | `jeff-python-sdlc-delivery-skill` | Unit, integration, E2E, lint, format, dependency verification |
| CI/CD | `jeff-python-sdlc-delivery-skill` | GitHub Actions, Docker, health, and local verification |
| Security | `jeff-security-review-skill` | Threat, secret, dependency, API, IAM, container findings and decision |
| Review | Feature, security, and delivery skills | Go, Conditional Go, or No-Go review |
| Prepare deployment | `jeff-infrastructure-delivery-skill` | Terraform/Docker/AWS plan, secrets, migration, rollback, smoke tests |
| Release observability | `jeff-release-observability-skill` | Health, logs, metrics, tracing, dashboards, alerts, smoke evidence |
| Deploy | Infrastructure + observability skills | Explicitly approved apply, rollout, health, and rollback verification |

The orchestrator saves a checkpoint and stops at specification, plan, backlog, implementation, CI, security, and deployment gates.

Natural-language prompts are preferred, but the orchestrator also defines these stage shortcuts:

```text
/sdlc-discover <feature>
/sdlc-spec <feature>
/sdlc-plan <feature>
/sdlc-backlog <feature>
/sdlc-implement <feature>
/sdlc-test <feature>
/sdlc-cicd <feature>
/sdlc-review <feature>
/sdlc-prepare-deploy <feature>
/sdlc-deploy <feature>
```

Stage commands do not bypass approval gates.

### Repository Skills

| Skill | Responsibility |
|---|---|
| `jeff-explore-code-skill` | Explore repositories, reverse-engineer features, trace call chains, investigate regressions, generate specs, gap analyses, RFCs, migration plans, and implementation plans |
| `jeff-feature-implementation-skill` | Implement approved features with repository evidence, focused tests, verification, and review |
| `jeff-project-generator-skill` | Create and configure GitHub Projects, Kanban views, fields, backlog items, and repository links |
| `jeff-python-sdlc-delivery-skill` | Deliver Python APIs through implementation sequencing, pytest, Ruff, GitHub Actions, Docker, observability, guarded deployment preparation, and verification |
| `jeff-sdlc-orchestrator-skill` | Run a feature through numbered SDLC stages, resume from checkpoints, and stop at approval gates |
| `jeff-sdd-ticket-skill` | Create specification-driven GitHub tickets and epic/story/subtask backlog breakdowns |
| `jeff-infrastructure-delivery-skill` | Prepare and validate Terraform, Docker, AWS, ECS/EKS, LocalStack, rollback, and guarded infrastructure apply |
| `jeff-security-review-skill` | Perform evidence-based threat, vulnerability, secret, dependency, API, and infrastructure security reviews |
| `jeff-release-observability-skill` | Configure health, logs, metrics, tracing, dashboards, alerts, smoke verification, and release evidence |
| `jeff-realmaster-skill` | Search, inspect, compare, and summarize RealMaster listings in an authenticated Chrome session |
| `jeff-web-search-skill` | Perform read-only website searches through the connected Chrome session |

### Anthropic and External Skill Sources

The repository keeps Jeff-owned skills separate from external skills:

- Jeff-owned project skills: `.github/skills/jeff-*`
- Anthropic project skills: `.github/external-skills/anthropic/`

Selected Anthropic Agent Skills include:

- Document processing: `docx`, `pdf`, `pptx`, `xlsx`, `doc-coauthoring`
- Development: `frontend-design`, `mcp-builder`, `webapp-testing`, `claude-api`
- Visual and creative: `canvas-design`, `algorithmic-art`, `theme-factory`, `slack-gif-creator`, `web-artifacts-builder`
- Enterprise communication: `internal-comms`, `brand-guidelines`, `academy-guide`, `discernment-nudge`

External catalog sources are cloned under `tools/`:

- `tools/anthropic-skills`: official Anthropic Agent Skills and plugin metadata
- `tools/awesome-claude-skills`: curated standalone and Composio-oriented Claude skills
- `tools/awesome-agent-skills`: curated external Agent Skills reference catalog

Jeff skills are stored in `.github/skills/` for project use. External skills are stored in `.github/external-skills/` and can also be synchronized to `C:\Users\jeffl\.copilot\skills\` for user-level use.

### Resume a Workflow

```text
Run the SDLC for "Add Todo priority".
Start at discovery.
Stop after each stage.
```

Resume from a completed checkpoint:

```text
Continue the Todo priority SDLC from the plan stage.
```

The orchestrator records the feature, completed stages, approved stages, artifacts, ticket, open decisions, unresolved failures, and next stage.

## Documentation

The `docs/` directory contains:

| Document | Purpose |
|---|---|
| `architecture.md` | System architecture and detailed design of the CrewAI SDLC POC |
| `crewai-sdlc-user-guide.md` | User guide for installing and running the reusable CrewAI SDLC core |
| `prompts/crewai-sdlc-setup-prompt.md` | Copy-paste agent prompt for installing and verifying the reusable core |
| `demo/crewai-sdlc-poc-demo.md` | Demo guide and walkthrough |
| `discovery/crewai-sdlc-poc-discovery.md` | Repository discovery report for the POC |
| `specs/crewai-sdlc-poc-current-state.md` | POC current-state specification |
| `specs/crewai-sdlc-poc-target-state.md` | Demo/docs target-state specification |
| `specs/crewai-sdlc-poc-gap-analysis.md` | Current vs target gap analysis |
| `plans/crewai-sdlc-poc-implementation-plan.md` | Demo and docs implementation plan |
| `sdlc/crewai-sdlc-poc-checkpoint.md` | SDLC checkpoint record |
| `sdlc/crewai-sdlc-poc-review.md` | Review evidence and decision |
| `crewai-demo.txt` | One-day CrewAI and FastAPI learning plan |
| `crewai-delivery-agent.txt` | Multi-agent code-delivery design |
| `code-explore.txt` | Repository exploration and investigation workflow |
| `code delivery skill.txt` | Code-delivery skill architecture |
| `code-sdlc.md` | Full software-discovery and software-architect platform vision |
| `todo-api-sdlc-flow.md` | Reduced implementation lifecycle for a Python Todo API |
| `experience.md` | Lessons learned from skill generation and GitHub Projects setup |

## Working Agreements

- Prefer repository evidence over assumptions.
- Generate specifications before implementation plans.
- Use test-first slices for application behavior.
- Keep specification, implementation, tests, CI/CD, security, infrastructure, observability, and deployment as reviewable layers.
- Keep local POC behavior distinct from production readiness.
- Verify every consequential outcome with commands or platform evidence.
- Never commit secrets or credentials.
- Never report infrastructure or deployment success without apply, rollout, health, and smoke-test evidence.
- Preserve existing behavior outside the approved scope.
