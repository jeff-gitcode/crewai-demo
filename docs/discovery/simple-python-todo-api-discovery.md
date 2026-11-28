# Simple Python Todo API Discovery

## Scope

Explore the current repository for a simple Python Todo API. This is discovery only; the desired behavior and persistence choice require confirmation during specification.

## Current state

- `docs/todo-api-sdlc-flow.md:1-4` describes a proposed FastAPI learning project, not a running service.
- `docs/crewai-demo.txt:44-80` contains an illustrative Todo model and two route snippets; it is documentation, not an application entry point.
- No tracked Todo API application, application dependency manifest, Todo API tests, or GitHub Actions workflow was found. Other Python scripts belong to external skills and are not the Todo service.
- There is no existing Todo API call chain or data store to trace.

## Existing proposal

`docs/todo-api-sdlc-flow.md:15-35` proposes FastAPI, Pydantic, CRUD, validation, and local testing. Its example contract at lines 53-73 describes a numeric ID, required non-empty title, completed flag, and POST, GET, PATCH, and DELETE endpoints. Lines 86-108 propose the following target flow, not current behavior:

```text
HTTP client -> FastAPI router -> service -> repository -> in-memory store or PostgreSQL
```

The functional requirements mention replacement or partial update at line 50, while the example contract only lists PATCH at lines 66-73. Resolve this during specification.

## Dependencies, affected components, and verification

- Proposed dependencies: Python, FastAPI, Pydantic, and a test runner; exact versions are not yet selected (`docs/todo-api-sdlc-flow.md:75-82`).
- Potential components: application entry point, request/response models, routes, storage, dependency configuration, tests, and local run instructions. Exact file names and architecture remain to be decided.
- Existing proposed tests and delivery steps are described in `docs/todo-api-sdlc-flow.md:190-260`; no executable Todo API tests were found.
- No API tests were run: there is no implementation to exercise.

## History and evidence limits

- Git history shows `ca78fce` introduced `docs/todo-api-sdlc-flow.md` as part of the Python SDLC delivery skill.
- A GitHub search for Todo-related pull requests returned no results.
- CodeGraph and GitNexus were unavailable; discovery used targeted source search and Git history instead.
- The worktree contains pre-existing modifications and untracked files; they were not altered by this discovery.

## Decisions for specification

- Confirm whether the existing FastAPI proposal is the desired API contract and whether PUT is required in addition to PATCH.
- Choose storage behavior, including whether data must persist across restarts.
- Confirm runtime, deployment scope, and any authentication or operational requirements.
