# CrewAI Demo

A personal software-delivery workspace that combines CrewAI, Copilot custom skills, repository discovery, specifications, implementation planning, testing, CI/CD, security review, infrastructure, observability, and GitHub Projects.

## Local Todo API

The Todo API requires Python 3.12 and [uv](https://docs.astral.sh/uv/). Install dependencies and run it locally:

```sh
uv sync --python 3.12 --locked
uv run --locked uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1 --no-access-log
```

Open `http://127.0.0.1:8000/docs` for the API documentation. Run tests and lint with:

```sh
uv run --locked pytest
uv run --locked ruff check app automation tests
uv run --locked ruff format --check app automation tests
```

The API has no authentication and is intended for local use only. Todos are held in one process's memory and are lost on restart; use a single worker.

For a local container:

```sh
docker build -t local-todo-api .
docker run --rm -p 127.0.0.1:8000:8000 local-todo-api
```

`GET /health` reports whether the process can respond. The API emits JSON lifecycle and request logs without request bodies or URLs; each response has a generated `X-Request-ID` header.

## Resources

- [GitHub repository](https://github.com/jeff-gitcode/crewai-demo)
- [GitHub Kanban project](https://github.com/users/jeff-gitcode/projects/2)
- [Documentation](docs/)
- [Jeff project skills](.github/skills/)
- [External project skills](.github/external-skills/)

## Project Skills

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

## Anthropic and External Skill Sources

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

## Step-by-Step SDLC Workflow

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

When a GitHub Project item is explicitly selected, it verifies and synchronizes its Status: `Backlog` at creation, `Ready` after the backlog gate and plan approval, `In progress` at implementation start, `In review` after tests pass, and `Done` after a successful review. `Done` does not imply deployment. No project item is created unless requested.

The separately prepared, disabled board-triggered workflow is documented in [SDLC Kanban automation](docs/sdlc/kanban-automation.md); activation and live verification require separate approval.

## Stage Commands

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

## Resume a Workflow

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

## Example Python Todo API Flow

The repository includes `docs/todo-api-sdlc-flow.md`, which describes a FastAPI/Pydantic Todo CRUD API and the following lifecycle:

```text
Product discovery
  -> Requirements and API contract
  -> Current/target-state spec
  -> Gap analysis
  -> Implementation plan
  -> Task breakdown
  -> Test-first implementation
  -> Unit/integration/E2E verification
  -> GitHub Actions CI
  -> Docker packaging
  -> Health and observability
  -> Guarded deployment
```

Example Copilot prompts:

```text
Use jeff-explore-code-skill to generate the current-state and target-state specs.
Use jeff-sdd-ticket-skill to create the Todo API implementation ticket.
Use jeff-python-sdlc-delivery-skill to implement the Todo API from docs/todo-api-sdlc-flow.md.
Add GitHub Actions CI and Docker packaging, but do not deploy or publish an image.
Run jeff-security-review-skill before release review.
Use jeff-infrastructure-delivery-skill to prepare ECS, but stop before apply.
Use jeff-release-observability-skill to define health checks, smoke tests, and rollback evidence.
Prepare ECS deployment for review, but stop before apply.
```

Cloud deployment and infrastructure mutation require explicit authorization. Infrastructure apply, credential creation, image publishing, registry mutation, AWS mutation, and deployment stop until Jeff approves them separately.

## Kanban

The project is connected to GitHub Project #2.

- Board view: **Kanban**
- Backlog: `Backlog`
- Ready: `Ready`
- Active: `In progress`
- Review: `In review`
- Complete: `Done`
- Planning fields: `Priority`, `Size`, `Estimate`, `Start date`, `Target date`

## Documentation

The `docs/` directory contains:

| Document | Purpose |
|---|---|
| `crewai-demo.txt` | One-day CrewAI and FastAPI learning plan |
| `crewai-delivery-agent.txt` | Multi-agent code-delivery design |
| `code-explore.txt` | Repository exploration and investigation workflow |
| `code delivery skill.txt` | Code-delivery skill architecture |
| `code-sdlc.md` | Full software-discovery and software-architect platform vision |
| `todo-api-sdlc-flow.md` | Reduced implementation lifecycle for a Python Todo API |
| `experience.md` | Lessons learned from skill generation and GitHub Projects setup |

## Repository Principles

- Prefer repository evidence over assumptions.
- Generate specifications before implementation plans.
- Use test-first slices for application behavior.
- Keep specification, implementation, tests, CI/CD, security, infrastructure, observability, and deployment as reviewable layers.
- Verify every consequential outcome with commands or platform evidence.
- Never commit secrets or credentials.
- Never report infrastructure or deployment success without apply, rollout, health, and smoke-test evidence.
- Preserve existing behavior outside the approved scope.
