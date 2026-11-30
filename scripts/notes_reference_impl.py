"""Reference Notes API and stage documents for offline harness runs.

`scripts/notes_sdlc_agent.py --engine scripted` answers with these instead of
calling a model. They exist so the runner and the chat window can be exercised
deterministically in tests, with no network and no multi-minute model latency.

This is fixture content, not generated evidence: a scripted run proves the
harness drives every stage, not that a model produced the code.
"""

from __future__ import annotations

IMPLEMENTATION: dict[str, str] = {
    "notes_api/__init__.py": '"""Notes API package."""\n',
    "notes_api/store.py": '''"""In-memory notes store."""

from __future__ import annotations

import threading
import uuid
from datetime import UTC, datetime
from typing import Any

_LOCK = threading.Lock()
_NOTES: dict[str, dict[str, Any]] = {}
_FIELDS = ("title", "body", "tags")


def _now() -> str:
    return datetime.now(UTC).isoformat()


def reset() -> None:
    with _LOCK:
        _NOTES.clear()


def create(title: str, body: str, tags: list[str]) -> dict[str, Any]:
    stamp = _now()
    note: dict[str, Any] = {
        "id": uuid.uuid4().hex,
        "title": title,
        "body": body,
        "tags": list(tags),
        "created_at": stamp,
        "updated_at": stamp,
    }
    with _LOCK:
        _NOTES[note["id"]] = note
    return dict(note)


def get(note_id: str) -> dict[str, Any] | None:
    with _LOCK:
        note = _NOTES.get(note_id)
    return dict(note) if note else None


def list_notes(
    limit: int, offset: int, tag: str | None, query: str | None
) -> tuple[list[dict[str, Any]], int]:
    with _LOCK:
        notes = [dict(note) for note in _NOTES.values()]
    if tag:
        notes = [note for note in notes if tag in note["tags"]]
    if query:
        needle = query.lower()
        notes = [
            note
            for note in notes
            if needle in note["title"].lower() or needle in note["body"].lower()
        ]
    notes.sort(key=lambda note: (note["created_at"], note["id"]), reverse=True)
    return notes[offset : offset + limit], len(notes)


def update(note_id: str, fields: dict[str, Any]) -> dict[str, Any] | None:
    with _LOCK:
        note = _NOTES.get(note_id)
        if note is None:
            return None
        for key in _FIELDS:
            if key in fields and fields[key] is not None:
                note[key] = list(fields[key]) if key == "tags" else fields[key]
        note["updated_at"] = _now()
        return dict(note)


def delete(note_id: str) -> bool:
    with _LOCK:
        return _NOTES.pop(note_id, None) is not None
''',
    "notes_api/api.py": '''"""HTTP surface for the notes resource."""

from __future__ import annotations

from fastapi import FastAPI, HTTPException, Query, Response, status
from pydantic import BaseModel, Field, field_validator

from notes_api import store


class NoteIn(BaseModel):
    title: str
    body: str = ""
    tags: list[str] = Field(default_factory=list)

    @field_validator("title")
    @classmethod
    def _title_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("title must not be blank")
        return value


class NotePatch(BaseModel):
    title: str | None = None
    body: str | None = None
    tags: list[str] | None = None

    @field_validator("title")
    @classmethod
    def _title_not_blank(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("title must not be blank")
        return value


app = FastAPI(title="Notes API")


@app.post("/notes", status_code=status.HTTP_201_CREATED)
def create_note(payload: NoteIn) -> dict:
    return store.create(payload.title, payload.body, payload.tags)


@app.get("/notes")
def list_notes(
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    tag: str | None = None,
    q: str | None = None,
) -> dict:
    items, total = store.list_notes(limit, offset, tag, q)
    return {"items": items, "total": total}


@app.get("/notes/{note_id}")
def get_note(note_id: str) -> dict:
    note = store.get(note_id)
    if note is None:
        raise HTTPException(status_code=404, detail="note not found")
    return note


@app.patch("/notes/{note_id}")
def patch_note(note_id: str, payload: NotePatch) -> dict:
    note = store.update(note_id, payload.model_dump(exclude_unset=True))
    if note is None:
        raise HTTPException(status_code=404, detail="note not found")
    return note


@app.delete("/notes/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_note(note_id: str) -> Response:
    if not store.delete(note_id):
        raise HTTPException(status_code=404, detail="note not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
''',
    "tests/test_notes_api.py": '''"""Notes API behaviour, one requirement at a time."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from notes_api import store
from notes_api.api import app


@pytest.fixture(autouse=True)
def _clean_store():
    store.reset()
    yield
    store.reset()


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


def _make(client: TestClient, title: str = "First note", **extra: object) -> dict:
    payload = {"title": title, "body": "", "tags": [], **extra}
    response = client.post("/notes", json=payload)
    assert response.status_code == 201
    return response.json()


def test_create_returns_the_stored_note(client: TestClient) -> None:
    note = _make(client, "Groceries", body="milk", tags=["home"])
    assert note["title"] == "Groceries"
    assert note["body"] == "milk"
    assert note["tags"] == ["home"]
    assert note["id"]
    assert note["created_at"] == note["updated_at"]


def test_blank_title_is_rejected(client: TestClient) -> None:
    assert client.post("/notes", json={"title": "   "}).status_code == 422
    assert client.post("/notes", json={"body": "no title"}).status_code == 422


def test_list_pages_with_limit_and_offset(client: TestClient) -> None:
    for index in range(3):
        _make(client, f"note {index}")
    first = client.get("/notes", params={"limit": 2}).json()
    assert first["total"] == 3
    assert len(first["items"]) == 2
    second = client.get("/notes", params={"limit": 2, "offset": 2}).json()
    assert len(second["items"]) == 1


@pytest.mark.parametrize("limit", [0, 101])
def test_limit_outside_range_is_rejected(client: TestClient, limit: int) -> None:
    assert client.get("/notes", params={"limit": limit}).status_code == 422


def test_filter_by_tag_and_search_query(client: TestClient) -> None:
    _make(client, "Groceries", body="milk and bread", tags=["home"])
    _make(client, "Standup", body="talk about Notes", tags=["work"])
    tagged = client.get("/notes", params={"tag": "work"}).json()
    assert [note["title"] for note in tagged["items"]] == ["Standup"]
    searched = client.get("/notes", params={"q": "MILK"}).json()
    assert [note["title"] for note in searched["items"]] == ["Groceries"]


def test_get_returns_404_for_unknown_id(client: TestClient) -> None:
    response = client.get("/notes/missing")
    assert response.status_code == 404
    assert response.json()["detail"] == "note not found"


def test_patch_updates_only_the_given_fields(client: TestClient) -> None:
    note = _make(client, "Draft", body="keep", tags=["a"])
    updated = client.patch(f"/notes/{note['id']}", json={"title": "Final"}).json()
    assert updated["title"] == "Final"
    assert updated["body"] == "keep"
    assert updated["tags"] == ["a"]
    assert client.patch("/notes/missing", json={"title": "x"}).status_code == 404


def test_delete_removes_the_note(client: TestClient) -> None:
    note = _make(client)
    assert client.delete(f"/notes/{note['id']}").status_code == 204
    assert client.get(f"/notes/{note['id']}").status_code == 404
    assert client.delete(f"/notes/{note['id']}").status_code == 404
''',
}

DOCUMENTS: dict[str, str] = {
    "docs/discovery/notes-api-discovery.md": """# Notes API discovery

## Entry points
- `app/main.py` mounts the Todo router and owns the FastAPI application object.
- `app/store.py` holds the in-memory Todo store and its lock.

## Call chain
1. `app/main.py` imports the router from `app/api.py`.
2. The router calls into `app/store.py`, which owns every mutation.
3. `tests/test_api.py` drives the surface through `fastapi.testclient.TestClient`.

## Dependencies
- fastapi, pydantic, pytest, httpx, ruff are already declared in `pyproject.toml`.

## Affected files
- New: `notes_api/__init__.py`, `notes_api/store.py`, `notes_api/api.py`, `tests/test_notes_api.py`.
- Unchanged: everything under `app/`.

## Tests and configuration
- `pyproject.toml` sets `testpaths = ["tests"]`, `pythonpath = ["."]`, and the
  pytest-playwright addopts, so the notes suite must live under `tests/`.

## Known technical debt
- The Todo store is a module-level dict with no reset helper, which makes
  isolation between tests awkward.

## Unknowns
- Ownership and persistence are not decided; both stay open decisions.
""",
    "docs/specs/notes-api-current-state.md": """# Notes API — current state

- The repository exposes a Todo resource only: create, read, list, update,
  delete, plus a health endpoint.
- Storage is an in-memory dictionary guarded by a lock; there is no notes model,
  no tagging, no search, and no pagination.
- Tests exist for the Todo surface (`tests/test_api.py`, `tests/test_store.py`)
  and are run by pytest with `pythonpath = ["."]`.

## Gaps that motivate the change
- No notes resource, so no requirement N1–N8 is satisfied today.
""",
    "docs/specs/notes-api-target-state.md": """# Notes API — target state

## Functional requirements
- N1 `POST /notes` creates a note and returns 201 with the stored note.
- N2 `GET /notes` lists notes with `limit` (1..100, default 20), `offset`,
  `tag`, and `q`, returning `{"items": [...], "total": int}`.
- N3 `GET /notes/{id}` returns the note or 404 `{"detail": "note not found"}`.
- N4 `PATCH /notes/{id}` updates any of title, body, tags, or 404.
- N5 `DELETE /notes/{id}` returns 204 or 404.
- N6 A note is `{id, title, body, tags, created_at, updated_at}`.
- N7 A blank or missing title is rejected with 422; a limit outside 1..100 is
  rejected with 422.
- N8 `q` matches title or body case-insensitively; `tag` matches one tag exactly.

## Acceptance criteria
- Every requirement above has at least one test in `tests/test_notes_api.py`.
- `pytest -q tests/test_notes_api.py`, `ruff check`, and `ruff format --check`
  pass.

## Non-functional requirements
- Pydantic validates every request body and query parameter.
- The store stays in-memory; no database or migration is introduced.

## Security
- Notes hold personal free text. There is no authentication in this scope, so
  the API must not be exposed publicly as-is.

## Observability
- Request logging is out of scope for the local proof of concept.

## Migration
- Additive only: a new package and a new test module. No existing route changes.

## Risks
- Unbounded note growth in memory is a memory-exhaustion risk, accepted locally.

## Open decisions
- Ownership and per-user scoping.
- Persistence technology.
- Cursor-based versus offset pagination for large collections.
""",
    "docs/specs/notes-api-gap-analysis.md": """# Notes API — gap analysis

| Requirement | Current | Target | Work |
| --- | --- | --- | --- |
| N1 create | absent | 201 + note | new route |
| N2 list | absent | paged envelope | new route |
| N3 get | absent | 200/404 | new route |
| N4 patch | absent | 200/404 | new route |
| N5 delete | absent | 204/404 | new route |
| N6 model | absent | six fields | new model |
| N7 validation | absent | 422 cases | pydantic |
| N8 search/filter | absent | q and tag | store query |

## Conclusion
All eight requirements are new. The Todo surface stays untouched, so the change
is additive and reversible by deleting the new package and test module.
""",
    "docs/plans/notes-api-implementation-plan.md": """# Notes API — implementation plan

## Slice 1 — failing test module (red)
- File: `tests/test_notes_api.py`
- Test: create, validation, list paging, search, get, patch, delete.
- Evidence: pytest exits non-zero because `notes_api` does not exist.

## Slice 2 — store
- File: `notes_api/store.py`
- Adds create/get/list/update/delete over a locked dict plus `reset()`.

## Slice 3 — HTTP surface
- File: `notes_api/api.py`
- Adds the five routes and the Pydantic validation for N7.

## Slice 4 — green and lint
- Command: `pytest -q tests/test_notes_api.py`, `ruff check`, `ruff format --check`.

## Rollback
- Delete `notes_api/` and `tests/test_notes_api.py`. Nothing else changes.

## Acceptance evidence
- A green notes suite, a clean ruff run, and the eight-heading report per stage.
""",
    "docs/backlog/notes-api-backlog-decision.md": """# Notes API — backlog decision

Backlog decision: deferred — this run has no approval to create a public issue
or a GitHub Project item, and creating one is a consequential public action.

## What does not exist
- Ticket: none.
- GitHub Project owner, number, item ID, URL: none.
- Verified Kanban status: not applicable, no item exists.

## Re-entry condition
- Resume when the maintainer approves issue creation for `jeff-gitcode/crewai-demo`,
  then create one implementation ticket with the specification and plan links and
  set its status to Backlog.
""",
    ".github/workflows/notes-api.yml": """name: notes-api

on:
  push:
    paths:
      - "notes_api/**"
      - "tests/test_notes_api.py"
      - ".github/workflows/notes-api.yml"
  pull_request:
    paths:
      - "notes_api/**"
      - "tests/test_notes_api.py"

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: pip install -e . pytest httpx ruff
      - run: python -m pytest -q tests/test_notes_api.py -o addopts=""
      - run: ruff check notes_api tests/test_notes_api.py
      - run: ruff format --check notes_api tests/test_notes_api.py
""",
    "docs/reviews/notes-api-review.md": """# Notes API — delivery review

## Specification coverage
- N1–N8 each have a test in `tests/test_notes_api.py`. No requirement is
  untested.

## Security
- No authentication and no rate limiting: the resource holds personal free text,
  so it must not be published without an auth story. Accepted for a local proof
  of concept.

## Architecture
- The package mirrors the existing Todo split of store plus router, so the new
  resource is consistent with the repository.

## Performance
- List is O(n) over the in-memory dict with a sort; acceptable at local scale.

## Test gaps
- No concurrency test for the store lock.
- No test for `offset` beyond the result count.

## Standards
- `ruff check` and `ruff format --check` are clean.

## Migration and rollback
- Additive change; rollback is deleting the package and the test module.

## Decision
Go — with the unauthenticated exposure limitation recorded above.
""",
    "docs/deploy/notes-api-deployment-plan.md": """# Notes API — deployment preparation

## Target environment
- None approved. The local proof of concept runs with `uvicorn` on 127.0.0.1.

## Image
- Not built. No registry or digest is approved.

## Secrets
- None required today. Adding authentication would require a signing secret.

## Migration sequence
- Not applicable: the store is in-memory and resets on restart.

## Rollback sequence
1. Stop the process.
2. Redeploy the previous revision.
3. Delete `notes_api/` from the image if the rollback includes the package.

## Smoke checks
- `GET /notes` returns `{"items": [], "total": 0}` on an empty store.
- `POST /notes` with a blank title returns 422.

## Stop conditions
- Any smoke check fails, or the target environment is unapproved.
""",
    "docs/sdlc/notes-api-checkpoint.md": """# Notes API SDLC Checkpoint

Feature: Add Notes API
Repository: jeff-gitcode/crewai-demo
Execution mode: full-workflow with scripted gate approvals
Current stage: closeout
Completed stages: discover, specify, plan, backlog, implement, test, ci/cd, review, prepare, deploy (deferred), closeout
Approved stages: specification, plan, backlog, implementation review, deployment
Completion criteria and user acceptance: criteria verified by the notes suite; user acceptance not yet recorded
Artifacts: docs/discovery, docs/specs, docs/plans, docs/backlog, docs/reviews, docs/deploy, docs/sdlc, .github/workflows/notes-api.yml, notes_api/, tests/test_notes_api.py
Backlog decision: deferred — no approval to create a public issue; revisit when issue creation is approved
Ticket: none
GitHub Project owner, number, item ID, and URL: none
Verified Kanban status: not applicable, no item exists
Deployment decision: deferred — local proof of concept only; revisit when a target environment is approved
Approved plan revision: docs/plans/notes-api-implementation-plan.md
Issue URL and item enrollment label: none
PR number, base revision, head revision, draft state: none, nothing was pushed
CI workflow, run ID, check ID, and conclusion: .github/workflows/notes-api.yml written, never executed
Pending Kanban transition: none
Open decisions: ownership, persistence, pagination strategy
Unresolved failures: none recorded
Next stage: none, the run is complete
Stop reason: awaiting POC acceptance
""",
}
