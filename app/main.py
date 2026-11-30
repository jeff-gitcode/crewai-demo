import json
import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request, Response

from app.models import Todo, TodoCreate, TodoUpdate
from app.notes import NoteStore, build_notes_router
from app.store import TodoStore

logger = logging.getLogger("todo_api")
if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(handler)
logger.setLevel(logging.INFO)
logger.propagate = False


def log_event(event: str, **fields: object) -> None:
    logger.info(json.dumps({"event": event, **fields}))


@asynccontextmanager
async def lifespan(app: FastAPI):
    log_event("startup")
    yield
    log_event("shutdown")


def create_app() -> FastAPI:
    app = FastAPI(title="Todo API", lifespan=lifespan)
    store = TodoStore()
    app.include_router(build_notes_router(NoteStore()))

    @app.middleware("http")
    async def log_request(request: Request, call_next):
        request_id = str(uuid.uuid4())
        started = time.monotonic()
        try:
            response = await call_next(request)
        except Exception:
            log_event(
                "request",
                request_id=request_id,
                method=request.method,
                status=500,
                duration_ms=round((time.monotonic() - started) * 1000, 2),
            )
            raise
        response.headers["X-Request-ID"] = request_id
        log_event(
            "request",
            request_id=request_id,
            method=request.method,
            status=response.status_code,
            duration_ms=round((time.monotonic() - started) * 1000, 2),
        )
        return response

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/todos", response_model=Todo, status_code=201)
    def create_todo(payload: TodoCreate) -> Todo:
        return store.create(payload.title, payload.completed)

    @app.get("/todos", response_model=list[Todo])
    def list_todos() -> list[Todo]:
        return store.list()

    @app.get("/todos/{todo_id}", response_model=Todo)
    def get_todo(todo_id: int) -> Todo:
        todo = store.get(todo_id)
        if todo is None:
            raise HTTPException(status_code=404, detail="Todo not found")
        return todo

    @app.patch("/todos/{todo_id}", response_model=Todo)
    def update_todo(todo_id: int, payload: TodoUpdate) -> Todo:
        todo = store.update(todo_id, payload.model_dump(exclude_unset=True))
        if todo is None:
            raise HTTPException(status_code=404, detail="Todo not found")
        return todo

    @app.delete("/todos/{todo_id}", status_code=204)
    def delete_todo(todo_id: int) -> Response:
        if not store.delete(todo_id):
            raise HTTPException(status_code=404, detail="Todo not found")
        return Response(status_code=204)

    return app


app = create_app()
