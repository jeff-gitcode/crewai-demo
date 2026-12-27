"""Pydantic models for the demo Todo API."""

from typing import Annotated, Any

from pydantic import (
    BaseModel,
    ConfigDict,
    StrictBool,
    StringConstraints,
    model_validator,
)

Title = Annotated[str, StringConstraints(strict=True, min_length=1, max_length=200)]


class TodoInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="before")
    @classmethod
    def reject_blank_title(cls, value: Any) -> Any:
        if isinstance(value, dict):
            title = value.get("title")
            if isinstance(title, str) and not title.strip():
                raise ValueError("title must not be blank")
        return value


class TodoCreate(TodoInput):
    title: Title
    completed: StrictBool = False


class TodoUpdate(TodoCreate):
    """PUT replaces the whole Todo; the shape matches TodoCreate."""


class Todo(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    title: str
    completed: bool
