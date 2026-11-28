# Simple Python Todo API: Target State

**Status:** Approved.

## Scope and decisions

Build a local Python Todo API using FastAPI and Pydantic. Store data in memory only; data is lost on restart. Support PATCH, not PUT. No authentication or cloud deployment is in scope. These choices were confirmed for this feature.

## Model and API contract

Todo responses are JSON objects with an integer `id`, a required non-empty string `title`, and a boolean `completed` defaulting to `false` on creation.

| Method | Path | Successful response | Error |
|---|---|---|---|
| POST | `/todos` | `201` and created Todo | `422` for invalid input |
| GET | `/todos` | `200` and a JSON array of Todos | — |
| GET | `/todos/{id}` | `200` and matching Todo | `404` if absent |
| PATCH | `/todos/{id}` | `200` and updated Todo | `404` if absent; `422` for invalid input |
| DELETE | `/todos/{id}` | `204` with no body | `404` if absent |

PATCH changes supplied fields and preserves omitted fields. A provided title must be non-empty, and provided values must satisfy their declared types. IDs are assigned by the service and uniquely identify current items.

Empty PATCH bodies, explicit null values, whitespace-only titles, and unknown fields in create or update requests return `422`.

## Acceptance criteria

- A developer can install dependencies, start the API locally, and access its OpenAPI documentation.
- A create, list, get, update, and delete sequence works using the contract above; a deleted or unknown Todo returns `404`.
- Invalid create or update inputs, including the validation cases above, return `422`, and omitted PATCH fields remain unchanged.
- Restarting the process clears Todo data; concurrent requests must not corrupt items or produce duplicate IDs.
- Automated unit and HTTP integration tests cover the CRUD and error paths; local run and test commands are documented.

## Architecture and dependencies

The existing proposal separates HTTP routing, validation, Todo behavior, and storage. The exact layout is a planning decision. Use Python 3.12 as the proposal's default, FastAPI, Pydantic, and pinned or locked dependencies. Tests should exercise both business/storage behavior and HTTP requests.

## Security, observability, and reliability

- Local demo only: no user accounts or authorization. Do not expose it publicly as an authenticated service.
- Do not commit credentials or secrets. Validate inputs and return predictable HTTP errors.
- Provide startup/shutdown and request-level logging without logging secrets; detailed logging design and a health endpoint belong to the later CI/CD stage.
- Memory is process-local, non-durable, and not shared across worker processes; use a single worker for this demo.

## Migration and rollout

There is no existing application data to migrate. Run locally only; no cloud deployment, image publication, or infrastructure mutation is authorized by this specification.

## Assumptions and later decisions

- The existing proposal's JSON contract and Python 3.12 baseline are the approved baseline.
- CI, container packaging, health checks, and any production deployment require their own later-stage scope and approvals.
