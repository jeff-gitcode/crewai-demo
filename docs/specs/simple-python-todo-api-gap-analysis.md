# Simple Python Todo API: Gap Analysis

## Current and target

The [current state](simple-python-todo-api-current-state.md) has documentation but no Todo API. The [target state](simple-python-todo-api-target-state.md) describes a local FastAPI CRUD API with in-memory storage.

| Area | Gap |
|---|---|
| Application | Add a runnable Python application and dependency configuration. |
| API and validation | Implement the documented Todo model, CRUD routes, error responses, and OpenAPI documentation. |
| Storage | Add concurrency-safe, process-local in-memory storage and ID assignment. |
| Verification | Add focused unit and HTTP integration tests and local run instructions. |
| Delivery | Later stages must separately determine CI, packaging, health, and deployment scope. |

## Risks and migration

In-memory data is lost at restart and cannot be shared across workers. No existing data migration is needed. The API has no authentication and is intended for local use only.

## Open decisions and evidence

The target specification and validation edge cases are approved. An approved implementation plan and local run/test evidence are required for delivery.
