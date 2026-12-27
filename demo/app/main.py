"""FastAPI entry point for the deterministic Todo API demo.

The endpoint contract mirrors the app produced by the CrewAI SDLC POC's
``generated_todo_app`` fallback: GET/POST /todos, GET/PUT/DELETE /todos/{id},
with 404 for unknown ids and 422 for invalid payloads.
"""

import json
import logging
import os
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request, Response, status

from app.models import Todo, TodoCreate, TodoUpdate
from app.store import TodoStore

logger = logging.getLogger("demo_todo_api")
if not logger.handlers:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(handler)
logger.setLevel(logging.INFO)
logger.propagate = False


def log_event(event: str, **fields: object) -> None:
    logger.info(json.dumps({"event": event, **fields}))


def create_app() -> FastAPI:
    store = TodoStore()

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        startup_failure = os.getenv("TODO_API_STARTUP_FAILURE")
        if startup_failure:
            raise RuntimeError(startup_failure)
        log_event("startup")
        store.reset()
        yield
        log_event("shutdown")

    app = FastAPI(
        title="CrewAI SDLC Demo Todo API",
        version="1.0.0",
        lifespan=lifespan,
    )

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

    @app.get("/todos", response_model=list[Todo])
    def list_todos() -> list[Todo]:
        return store.list()

    @app.post("/todos", response_model=Todo, status_code=status.HTTP_201_CREATED)
    def create_todo(payload: TodoCreate) -> Todo:
        return store.create(payload)

    @app.get("/todos/{todo_id}", response_model=Todo)
    def get_todo(todo_id: int) -> Todo:
        todo = store.get(todo_id)
        if todo is None:
            raise HTTPException(status_code=404, detail="Todo not found")
        return todo

    @app.put("/todos/{todo_id}", response_model=Todo)
    def update_todo(todo_id: int, payload: TodoUpdate) -> Todo:
        todo = store.update(todo_id, payload)
        if todo is None:
            raise HTTPException(status_code=404, detail="Todo not found")
        return todo

    @app.delete("/todos/{todo_id}", status_code=status.HTTP_204_NO_CONTENT)
    def delete_todo(todo_id: int) -> Response:
        if not store.delete(todo_id):
            raise HTTPException(status_code=404, detail="Todo not found")
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    return app


app = create_app()
