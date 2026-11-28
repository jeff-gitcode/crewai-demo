from typing import Annotated, Any

from pydantic import (
    BaseModel,
    ConfigDict,
    StrictBool,
    StringConstraints,
    model_validator,
)

Title = Annotated[str, StringConstraints(strict=True, min_length=1)]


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


def update_json_schema(schema: dict[str, Any]) -> None:
    schema["minProperties"] = 1
    for field in schema["properties"].values():
        options = field.pop("anyOf", None)
        if options is not None:
            field.update(
                next(option for option in options if option.get("type") != "null")
            )


class TodoUpdate(TodoInput):
    model_config = ConfigDict(extra="forbid", json_schema_extra=update_json_schema)

    title: Title | None = None
    completed: StrictBool | None = None

    @model_validator(mode="before")
    @classmethod
    def require_non_null_changes(cls, value: Any) -> Any:
        if isinstance(value, dict) and (
            not value or any(v is None for v in value.values())
        ):
            raise ValueError("provide at least one non-null field")
        return value


class Todo(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: int
    title: str
    completed: bool
