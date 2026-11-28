# CrewAI Demo

A personal software-delivery workspace that combines CrewAI, Copilot custom skills, code knowledge tools, specifications, implementation planning, testing, CI/CD, and GitHub Projects.

## Resources

- [GitHub repository](https://github.com/jeff-gitcode/crewai-demo)
- [GitHub Kanban project](https://github.com/users/jeff-gitcode/projects/2)
- [Documentation](docs/)
- [Project-level skills](.github/skills/)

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

The skills are stored in `.github/skills/` for project use and can also be synchronized to `C:\Users\jeffl\.copilot\skills\` for user-level use.

## Software Delivery Workflow

1. **Discover** the repository, entry points, dependencies, tests, and relevant git history.
2. **Specify** the current state, target state, requirements, acceptance criteria, risks, and gaps.
3. **Plan** ordered implementation tasks with affected files and verification.
4. **Create backlog work** in the GitHub Kanban project when needed.
5. **Implement** the approved change with focused test-first slices.
6. **Test** unit, integration, API, and end-to-end behavior.
7. **Verify** lint, formatting, dependencies, CI, container, health, and observability.
8. **Review** the diff and report unresolved risks.
9. **Deploy** only after explicit environment and authorization approval.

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
Use jeff-python-sdlc-delivery-skill to implement the Todo API from docs/todo-api-sdlc-flow.md.
Add GitHub Actions CI and Docker packaging, but do not deploy or publish an image.
Prepare ECS deployment for review, but stop before apply.
Create an SDD backlog ticket and add it to project 2.
```

Cloud deployment and infrastructure mutation require explicit authorization. The Python delivery skill stops before apply, credential creation, image publishing, or cloud resource changes unless separately approved.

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
- Keep architecture, implementation, tests, CI/CD, observability, and deployment as reviewable layers.
- Verify every consequential outcome with commands or platform evidence.
- Never commit secrets or credentials.
- Preserve existing behavior outside the approved scope.
