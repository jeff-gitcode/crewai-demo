# Simple Python Todo API - SDLC Flow

> Scope: A small REST API for one learning project. This flow translates the platform-level SDLC in `code-sdlc.md` into a short, implementable lifecycle for a single FastAPI service.

## 1. Product Discovery

### Problem

Build a Python REST API that demonstrates the complete basic SDLC from requirements through deployment:

- create Todo items
- list Todo items
- read, update, and delete an individual Todo
- validate input and return predictable HTTP responses
- demonstrate unit, integration, and CI/CD workflows

### Goals

- Provide a working FastAPI Todo CRUD API
- Use Pydantic for request and response validation
- Keep the first version stateless or use PostgreSQL if persistence is included in the target scope
- Preserve a clear path from specification to implementation
- Demonstrate testing and artifact generation

### Non-goals

- Multi-tenant authorization
- Distributed ingestion or knowledge graph functionality
- Neo4j, OpenSearch, SQS, Redis, ECS, or Kubernetes
- Production-grade observability infrastructure
- User accounts or authentication

### Success Criteria

- Every documented CRUD operation works through HTTP
- Invalid requests return `422` or the agreed validation response
- Missing Todos return `404`
- Automated tests cover normal and error paths
- A developer can run, test, and build the API locally

## 2. Requirements

### Functional Requirements

| ID | Requirement |
|---|---|
| FR-1 | A client can create a Todo with a title and optional completed state |
| FR-2 | A client can list all Todos |
| FR-3 | A client can retrieve a Todo by numeric ID |
| FR-4 | A client can replace or partially update a Todo |
| FR-5 | A client can delete a Todo |
| FR-6 | The API returns JSON |
| FR-7 | Validation errors identify invalid fields |

### Todo Model

```text
id: integer
title: string, required, non-empty
completed: boolean, defaults to false
```

### API Contract

| Method | Endpoint | Success | Failure |
|---|---|---|---|
| POST | `/todos` | `201` with Todo | `422` for invalid input |
| GET | `/todos` | `200` with Todo array | - |
| GET | `/todos/{id}` | `200` with Todo | `404` if absent |
| PATCH | `/todos/{id}` | `200` with updated Todo | `404` or `422` |
| DELETE | `/todos/{id}` | `204` | `404` if absent |

### Non-functional Requirements

- Python 3.12 or the project-approved version
- FastAPI and Pydantic
- Dependency versions pinned by lock or requirements file
- Unit and API tests
- Clear application startup and test commands
- No secrets in source control

## 3. Current-State and Target-State Design

### Current State

No Python Todo API implementation or established application structure is defined in this repository.

### Target State

```text
HTTP Client
  -> FastAPI router
  -> Pydantic request/response models
  -> Todo service
  -> Repository
  -> In-memory store or PostgreSQL
```

Keep HTTP concerns in the router, business behavior in the service, and persistence behind a repository interface. This allows an in-memory implementation for the demo and a database implementation later.

### High-Level Architecture

```text
main.py
  -> routers/todos.py
  -> services/todo_service.py
  -> repositories/todo_repository.py
  -> in-memory or database store
```

## 4. Gap Analysis

| Area | Current | Target | Gap |
|---|---|---|---|
| Runtime | Not implemented | FastAPI service | Create application and dependencies |
| Data model | Not implemented | Pydantic Todo models | Add request and response schemas |
| Persistence | Not implemented | Repository abstraction | Implement in-memory repository |
| API | Not implemented | CRUD endpoints | Implement routed operations |
| Tests | Not implemented | Unit and integration tests | Add pytest coverage |
| CI | Not implemented | Build, lint, test | Add GitHub Actions |

## 5. Implementation Plan

### Phase 1 - Project Scaffold

- Create the Python project structure
- Add dependencies
- Configure application startup
- Define environment-independent tests

### Phase 2 - Domain and API Models

- Add `Todo` response model
- Add create and update request models
- Add shared HTTP error shapes

### Phase 3 - Repository

- Add a repository interface
- Implement an in-memory Todo repository
- Use numeric IDs
- Guard access during concurrent requests

### Phase 4 - CRUD Service

- Create Todo
- List Todos
- Retrieve by ID
- Update title/completed state
- Delete by ID
- Return not-found and validation behavior consistently

### Phase 5 - HTTP Routes

- Add `POST /todos`
- Add `GET /todos`
- Add `GET /todos/{todo_id}`
- Add `PATCH /todos/{todo_id}`
- Add `DELETE /todos/{todo_id}`

### Phase 6 - Tests

- Test model validation
- Test service behavior
- Test every route
- Test missing Todo paths
- Test invalid request paths
- Verify OpenAPI documentation

### Phase 7 - Delivery

- Add GitHub Actions for lint and test
- Build a container image if Docker is selected
- Document local run commands
- Publish a release or container artifact if required

## 6. Task Breakdown

| Epic | Story | Subtasks |
|---|---|---|
| Project Setup | Create runnable FastAPI project | scaffold; dependencies; configuration |
| Todo Domain | Model Todo behavior | response model; create model; update model |
| Persistence | Store Todos | repository interface; in-memory implementation |
| CRUD API | Expose HTTP operations | create; list; get; update; delete |
| Quality | Verify behavior | unit tests; API tests; lint |
| Delivery | Automate verification | GitHub Actions; Docker; runbook |

## 7. Development Sequence

```text
Requirement
  -> Acceptance criteria
  -> Failing unit/API test
  -> Minimal implementation
  -> Passing test
  -> Next slice
  -> Integration verification
  -> Review
  -> CI/CD
  -> Delivery
```

Use test-first slices:

1. create and list Todos
2. get and update a Todo
3. delete a Todo
4. validation and not-found behavior

## 8. Testing Strategy

### Unit Tests

- Todo model validation
- Repository operations
- Service operations
- ID assignment
- Update behavior

### Integration Tests

- POST then GET
- PATCH then GET
- DELETE then GET
- Invalid title
- Duplicate or stale operations
- Missing Todo

### End-to-End Scenario

```text
Start API
  -> POST /todos
  -> GET /todos
  -> GET /todos/{id}
  -> PATCH /todos/{id}
  -> DELETE /todos/{id}
  -> GET /todos/{id} returns 404
```

## 9. CI/CD

The first pipeline should run:

- dependency installation
- format check
- lint
- unit tests
- API/integration tests
- Docker build, if containerization is included
- security scan for dependencies

Recommended deployment for the demo:

- Docker container
- Local uvicorn
- Optional AWS ECS deployment later

## 10. Observability

The demo minimum should include:

- application startup and shutdown logs
- structured request logs
- request ID or correlation ID for troubleshooting
- health endpoint
- basic process metrics in later phases

Full OpenTelemetry, Prometheus, Grafana, and Loki setup belongs in a later platform phase rather than the MVP.

## 11. Deliverables

- `specs/todo-api-current-state.md`
- `specs/todo-api-target-state.md`
- `plans/todo-api-implementation-plan.md`
- `src/` or `app/` application code
- `tests/` unit and integration tests
- `Dockerfile`, if containerized
- `.github/workflows/ci.yml`
- `README.md`
- root-cause or review report only when a defect or review requires it

## 12. Acceptance Checklist

- [ ] FastAPI service starts locally
- [ ] OpenAPI documentation is available
- [ ] CRUD endpoints follow the API contract
- [ ] Pydantic validation rejects invalid input
- [ ] Missing Todos return `404`
- [ ] Unit and integration tests pass
- [ ] CI runs the test and lint commands
- [ ] No secrets or credentials are committed
- [ ] Run and test instructions are documented
