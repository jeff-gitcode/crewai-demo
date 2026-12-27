"""Deterministic fallback factory for the generated Todo API."""

from contextlib import asynccontextmanager
from os import getenv
from threading import Lock

from fastapi import FastAPI, HTTPException, Response, status
from pydantic import BaseModel, ConfigDict, Field

KNOWN_VALID_TODO_TITLE = "generated fallback todo"

PROVIDER_CREDENTIAL_ENV_VARS = (
    "OPENAI_API_KEY",
    "ANTHROPIC_API_KEY",
    "GOOGLE_API_KEY",
    "GEMINI_API_KEY",
    "AZURE_OPENAI_API_KEY",
    "GROQ_API_KEY",
    "MISTRAL_API_KEY",
)


def provider_credentials_configured(environ=None) -> bool:
    """Return True only when at least one supported provider credential is non-empty."""
    if environ is None:
        environ = getenv
    if callable(environ):
        return any(bool(environ(name)) for name in PROVIDER_CREDENTIAL_ENV_VARS)
    return any(bool(environ.get(name, "").strip()) for name in PROVIDER_CREDENTIAL_ENV_VARS)


def select_todo_app(llm_app_factory=None, environ=None):
    """Select the deterministic fallback without credentials; optionally use an LLM factory."""
    if provider_credentials_configured(environ) and llm_app_factory is not None:
        return llm_app_factory()
    return create_fallback_app()


class TodoCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=200)
    completed: bool = False


class TodoUpdate(TodoCreate):
    pass


class Todo(BaseModel):
    id: int
    title: str = Field(min_length=1, max_length=200)
    completed: bool


class TodoStore:
    def __init__(self) -> None:
        self._todos: dict[int, Todo] = {}
        self._next_id = 1
        self._lock = Lock()

    def reset(self) -> None:
        with self._lock:
            self._todos.clear()
            self._next_id = 1

    def list(self) -> list[Todo]:
        with self._lock:
            return [todo.model_copy(deep=True) for todo in self._todos.values()]

    def get(self, todo_id: int) -> Todo | None:
        with self._lock:
            todo = self._todos.get(todo_id)
            return todo.model_copy(deep=True) if todo else None

    def create(self, payload: TodoCreate) -> Todo:
        with self._lock:
            todo = Todo(
                id=self._next_id,
                title=payload.title,
                completed=payload.completed,
            )
            self._todos[self._next_id] = todo
            self._next_id += 1
            return todo.model_copy(deep=True)

    def update(self, todo_id: int, payload: TodoUpdate) -> Todo | None:
        with self._lock:
            if todo_id not in self._todos:
                return None
            todo = Todo(
                id=todo_id,
                title=payload.title,
                completed=payload.completed,
            )
            self._todos[todo_id] = todo
            return todo.model_copy(deep=True)

    def delete(self, todo_id: int) -> bool:
        with self._lock:
            return self._todos.pop(todo_id, None) is not None


def create_fallback_app() -> FastAPI:
    """Create a known-valid deterministic fallback Todo application."""
    store = TodoStore()

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        startup_failure = getenv("TODO_API_STARTUP_FAILURE")
        if startup_failure:
            raise RuntimeError(startup_failure)
        store.reset()
        yield

    application = FastAPI(
        title="Generated Todo API",
        version="1.0.0",
        lifespan=lifespan,
    )

    @application.get("/todos", response_model=list[Todo])
    def list_todos() -> list[Todo]:
        return store.list()

    @application.get("/todos/{todo_id}", response_model=Todo)
    def get_todo(todo_id: int) -> Todo:
        todo = store.get(todo_id)
        if todo is None:
            raise HTTPException(status_code=404, detail="Todo not found")
        return todo

    @application.post(
        "/todos",
        response_model=Todo,
        status_code=status.HTTP_201_CREATED,
    )
    def create_todo(payload: TodoCreate) -> Todo:
        return store.create(payload)

    @application.put("/todos/{todo_id}", response_model=Todo)
    def update_todo(todo_id: int, payload: TodoUpdate) -> Todo:
        todo = store.update(todo_id, payload)
        if todo is None:
            raise HTTPException(status_code=404, detail="Todo not found")
        return todo

    @application.delete("/todos/{todo_id}", status_code=status.HTTP_204_NO_CONTENT)
    def delete_todo(todo_id: int) -> Response:
        if not store.delete(todo_id):
            raise HTTPException(status_code=404, detail="Todo not found")
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    return application
