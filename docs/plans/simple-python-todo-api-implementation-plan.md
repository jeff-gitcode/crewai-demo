# Simple Python Todo API: Implementation Plan

**Status:** Approved.

## Basis and scope

- [Discovery](../discovery/simple-python-todo-api-discovery.md), [current state](../specs/simple-python-todo-api-current-state.md), [approved target state](../specs/simple-python-todo-api-target-state.md), and [gap analysis](../specs/simple-python-todo-api-gap-analysis.md).
- Deliver a local FastAPI CRUD API with process-local memory, PATCH updates, validation, tests, and local instructions. No authentication, cloud deployment, image publication, or infrastructure changes.
- Preserve existing documentation and unrelated worktree changes. No Todo data migration is needed.

## Proposed files

- `pyproject.toml` and a dependency lock file: Python 3.12 project, runtime and test dependencies, and test/lint configuration.
- `app/main.py`: FastAPI application, lifecycle logging, request logging without sensitive values, and routes.
- `app/models.py`: Pydantic request and response models and input validation.
- `app/store.py`: concurrency-safe in-memory CRUD operations and ID assignment.
- `tests/`: focused model/store unit tests and HTTP integration tests.
- `README.md`: installation, single-worker local startup, tests, and in-memory limitations.

This is a proposed minimal layout; adjust names if implementation reveals a repository constraint. Keep routing, validation, and storage responsibilities separate without adding an unnecessary service layer.

## Ordered tasks

1. **Runtime and scaffold.** Verify or provision Python 3.12 using an available environment manager, then define dependencies and a reproducible lock. Add a minimal application and test setup. The current `python3` is 3.14; `python3.12` is not on PATH and `uv` is available. If Python 3.12 cannot be provisioned, stop rather than silently changing the approved baseline.
2. **Model and validation.** Write failing tests, then implement the Todo, create, and PATCH schemas. Reject invalid types, empty or whitespace-only titles, explicit nulls, unknown fields, and empty PATCH objects with `422`. Preserve omitted fields on updates.
3. **Storage.** Write store tests, then implement create/list/get/update/delete with unique integer IDs and synchronized access. Verify concurrent creation and updates do not corrupt state.
4. **HTTP behavior.** Add tests and routes for POST and GET `/todos`, GET and PATCH `/todos/{id}`, and DELETE `/todos/{id}`. Verify status codes, JSON shapes, `404`, `422`, and empty `204` bodies. Run focused tests after each slice.
5. **Local observability and documentation.** Add startup/shutdown and request-level logs without request bodies or secrets. Document single-worker local startup, data loss on restart, and test commands.
6. **Verification.** Run the configured formatter and linter, unit and HTTP integration tests, and a real local-server CRUD smoke sequence. Verify OpenAPI and restart data loss. Record exact commands and results. Stop on failure.

## Acceptance evidence

Map each criterion in the target specification to test output or a recorded local smoke check, including partial update preservation, each invalid input case, missing items, concurrent IDs, and restart behavior. Verify `204` has no response body. Test the application in Python 3.12, not only the host default.

## Risks, rollout, and rollback

- Memory is reset on restart and not shared across workers: document local single-worker use.
- Input validation and concurrent mutations require focused tests; do not infer safety from endpoint-only tests.
- There is no existing application or data to migrate. To roll back, stop the local service and revert the implementation changes through normal reviewed Git operations; no persistent Todo data can be recovered.
- CI, container packaging, health checks, and deployment belong to later stages and require separate scope and approvals.

## Dependencies and gates

- Specification approval: complete.
- Plan approval: complete.
- Backlog creation: only if requested and approved; no GitHub Project item is currently selected.
- Human review is required after implementation and testing, before CI/CD or infrastructure changes.
