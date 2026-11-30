import threading
from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, Path, Query, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator


class NoteCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=200)
    content: str = Field(default="", max_length=10_000)

    @field_validator("title")
    @classmethod
    def title_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("title must not be blank")
        return value


class NoteUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=1, max_length=200)
    content: str | None = Field(default=None, max_length=10_000)

    @field_validator("title")
    @classmethod
    def title_not_blank(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("title must not be blank")
        return value


class Note(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    title: str
    content: str
    created_at: datetime
    updated_at: datetime


class NoteStore:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._notes: dict[int, Note] = {}
        self._next_id = 1

    def create(self, payload: NoteCreate) -> Note:
        with self._lock:
            now = datetime.now(UTC)
            note = Note(
                id=self._next_id,
                title=payload.title,
                content=payload.content,
                created_at=now,
                updated_at=now,
            )
            self._notes[note.id] = note
            self._next_id += 1
            return note

    def list(self, limit: int, offset: int) -> list[Note]:
        with self._lock:
            notes = sorted(self._notes.values(), key=lambda note: note.id)
            return notes[offset : offset + limit]

    def get(self, note_id: int) -> Note | None:
        with self._lock:
            return self._notes.get(note_id)

    def update(self, note_id: int, payload: NoteUpdate) -> Note | None:
        with self._lock:
            current = self._notes.get(note_id)
            if current is None:
                return None
            changes = payload.model_dump(exclude_none=True)
            updated = current.model_copy(
                update={**changes, "updated_at": datetime.now(UTC)}
            )
            self._notes[note_id] = updated
            return updated

    def delete(self, note_id: int) -> bool:
        with self._lock:
            return self._notes.pop(note_id, None) is not None


def build_notes_router(store: NoteStore) -> APIRouter:
    router = APIRouter(prefix="/notes", tags=["notes"])
    note_id = Path(ge=1)

    @router.post("", response_model=Note, status_code=201)
    def create_note(payload: NoteCreate) -> Note:
        return store.create(payload)

    @router.get("", response_model=list[Note])
    def list_notes(
        limit: int = Query(default=20, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
    ) -> list[Note]:
        return store.list(limit=limit, offset=offset)

    @router.get("/{note_id}", response_model=Note)
    def get_note(note_id: int = note_id) -> Note:
        note = store.get(note_id)
        if note is None:
            raise HTTPException(status_code=404, detail="note not found")
        return note

    @router.patch("/{note_id}", response_model=Note)
    def update_note(payload: NoteUpdate, note_id: int = note_id) -> Note:
        note = store.update(note_id, payload)
        if note is None:
            raise HTTPException(status_code=404, detail="note not found")
        return note

    @router.delete("/{note_id}", status_code=204, response_class=Response)
    def delete_note(note_id: int = note_id) -> Response:
        if not store.delete(note_id):
            raise HTTPException(status_code=404, detail="note not found")
        return Response(status_code=204)

    return router
