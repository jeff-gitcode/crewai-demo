---
name: jeff-python-sdlc-delivery-skill
description: "Use when Jeff asks to deliver a Python API or Todo API through the full local SDLC: translate a specification into implementation slices, configure FastAPI and Pydantic, add pytest unit/integration/E2E tests, lint and format with Ruff, create GitHub Actions CI, add Docker packaging, implement health and structured logging, review deployment readiness, and optionally prepare or execute guarded deployment. Use with feature implementation and project backlog skills."
---

# Jeff Python SDLC Delivery Skill

Deliver a Python API from an approved specification through code, tests, CI/CD, containerization, observability, review, and optional deployment.

This skill orchestrates delivery phases; it does not replace repository discovery or application implementation. For a new Todo API, start with `jeff-explore-code-skill` for requirements and plan review, then `jeff-feature-implementation-skill` for application code when implementation is requested.

## Delivery gates

### Gate 1: specification

Require an approved or otherwise explicit specification containing:

- functional requirements
- API contract
- acceptance criteria
- persistence choice
- test scope
- target runtime
- deployment scope
- security and observability requirements

If these are absent, generate or review them first. Do not silently choose a cloud target or production behavior.

### Gate 2: local implementation

Confirm or create:

- Python 3.12 runtime by default unless the specification or repository pins another version
- FastAPI application
- Pydantic request and response models
- repository/service separation when the project justifies it
- CRUD behavior matching the contract
- OpenAPI documentation

### Gate 3: tests

Use pytest. Add:

- unit tests for models, services, and repository behavior
- API integration tests for HTTP status, body, validation, and missing resources
- E2E tests for critical create/list/get/update/delete sequences

Run the smallest relevant suite first, then the full suite. Treat coverage targets as a gate only when the specification requires one.

### Gate 4: code quality

Configure or run:

- Ruff format and lint
- dependency lock or pinned requirements
- static type checking only when the repository already uses or requests it
- dependency vulnerability scanning

Do not introduce a second formatter or type-checker without a repository convention or explicit request.

### Gate 5: CI

Create `.github/workflows/ci.yml` only when requested or explicitly included in the specification.

The pipeline should:

1. select the pinned Python version
2. install dependencies
3. run format and lint checks
4. run unit and integration tests
5. run a dependency security scan
6. build the container if Docker is in scope
7. preserve test and lint outputs for diagnosis

Use least-privilege GitHub Actions permissions and pin actions to immutable commits or the repository's existing convention.

### Gate 6: containerization

Create a Dockerfile only when containerization is approved.

- use a supported Python base image
- run as a non-root user
- expose the configured application port
- use a health check
- keep secrets out of image layers
- verify the image locally
- document build and run commands

### Gate 7: observability

Add the minimum explicit in the specification:

- startup/shutdown logging
- structured application logs
- request or correlation IDs
- `/health` or `/healthz`
- process metrics only when an established metrics stack is selected
- OpenTelemetry, Prometheus, Grafana, or Loki only when explicitly requested

Do not label an endpoint production-ready solely because it logs or exposes health.

### Gate 8: deployment

Deployment is a separate consequential gate.

Before proposing deployment:

- identify the target environment
- identify AWS credentials or GitHub secrets required
- verify infrastructure ownership
- verify rollback strategy
- verify database migrations
- verify smoke tests
- verify health and readiness behavior

Never deploy, mutate cloud infrastructure, create credentials, or publish secrets unless Jeff explicitly approves that deployment operation.

For AWS/ECS later, prepare Terraform and deployment documentation but do not apply infrastructure without explicit approval.

## Todo API baseline

For a simple Todo API:

```text
POST   /todos       201
GET    /todos       200
GET    /todos/{id}  200 or 404
PATCH  /todos/{id}  200 or 404/422
DELETE /todos/{id}  204 or 404
```

Pydantic Todo data:

```text
id: integer
title: non-empty string
completed: boolean, default false
```

Use the repository's requested persistence choice. The MVP may use an in-memory repository, but separate HTTP, service, and persistence concerns so a database implementation can replace it.

## Implementation sequence

Use small test-first slices:

1. project scaffold and dependency configuration
2. create and list Todos
3. get and update Todos
4. delete Todos
5. validation and not-found behavior
6. OpenAPI and health behavior
7. unit, integration, and E2E suites
8. lint, formatting, and dependency scan
9. CI workflow
10. Docker packaging
11. observability
12. deployment preparation or explicit deployment
13. smoke verification and review

Do not combine infrastructure, deployment, and application changes in an unexplained batch. Preserve a rollback point after each major layer.

## GitHub backlog integration

When a backlog ticket is needed, use `jeff-project-generator-skill` to create or update the repository issue and add it to the Kanban project.

A delivery ticket should include:

- problem and goal
- acceptance criteria
- API contract
- implementation tasks
- test plan
- CI/CD and container scope
- observability scope
- deployment target and rollback
- open decisions

## Required verification

Before success:

- application starts with documented commands
- OpenAPI is available
- CRUD and error behavior match acceptance criteria
- unit and API tests pass
- full test command is recorded
- lint and format checks pass
- dependency scan has no unresolved blocking issue
- CI workflow is valid
- container builds and runs locally if containerized
- health endpoint passes locally
- no secrets or credentials are committed
- deployment status is accurately reported

## Review output

Return:

```markdown
# Python API Delivery Report

## Outcome
## Implemented Layers
## Verification
- Commands:
- Outcomes:
## CI/CD
## Container
## Observability
## Deployment
## Residual Risks
```

## Guardrails

- Follow the specification and repository conventions.
- Do not substitute a database or deployment target without approval.
- Do not add authentication, authorization, or multi-tenancy beyond the specification.
- Do not generate secrets or commit `.env` credentials.
- Do not push images or deploy cloud resources unless explicitly requested and authorized.
- Do not claim CI, Docker, or deployment success without command or platform evidence.
- Keep cloud infrastructure changes separate and reviewable.
