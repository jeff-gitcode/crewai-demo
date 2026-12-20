"""Deterministic stage outputs for CLI-level E2E tests."""

import json
from pathlib import Path

from crewai_sdlc_poc.tasks import (
    ApiEndpoint,
    DesignOutput,
    GeneratedTestsOutput,
    ImplementationOutput,
    RepairOutput,
    RequirementsOutput,
    ReviewOutput,
    SourceFile,
)

APP_SOURCE = '''from fastapi import FastAPI, HTTPException, Response, status
from pydantic import BaseModel, Field


class TodoCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    completed: bool = False


class Todo(TodoCreate):
    id: int


app = FastAPI(title="Generated Todo API")
_todos: dict[int, Todo] = {}
_next_id = 1


@app.get("/todos")
def list_todos() -> list[Todo]:
    return list(_todos.values())


@app.get("/todos/{todo_id}")
def get_todo(todo_id: int) -> Todo:
    todo = _todos.get(todo_id)
    if todo is None:
        raise HTTPException(status_code=404, detail="not found")
    return todo


@app.post("/todos", status_code=status.HTTP_201_CREATED)
def create_todo(payload: TodoCreate) -> Todo:
    global _next_id
    todo = Todo(id=_next_id, **payload.model_dump())
    _next_id += 1
    _todos[todo.id] = todo
    return todo


@app.put("/todos/{todo_id}")
def update_todo(todo_id: int, payload: TodoCreate) -> Todo:
    if todo_id not in _todos:
        raise HTTPException(status_code=404, detail="not found")
    todo = Todo(id=todo_id, **payload.model_dump())
    _todos[todo_id] = todo
    return todo


@app.delete("/todos/{todo_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_todo(todo_id: int) -> Response:
    if _todos.pop(todo_id, None) is None:
        raise HTTPException(status_code=404, detail="not found")
    return Response(status_code=204)
'''

APP_TEST = '''from fastapi.testclient import TestClient

from main import app

client = TestClient(app)


def test_todo_crud_and_error_codes():
    assert client.get("/todos").status_code == 200
    created = client.post("/todos", json={"title": "task"})
    assert created.status_code == 201
    todo_id = created.json()["id"]
    assert client.get(f"/todos/{todo_id}").json()["title"] == "task"
    updated = client.put(f"/todos/{todo_id}", json={"title": "done", "completed": True})
    assert updated.status_code == 200
    assert updated.json()["completed"] is True
    assert client.get("/todos/999").status_code == 404
    assert client.post("/todos", json={"title": ""}).status_code == 422
    assert client.delete(f"/todos/{todo_id}").status_code == 204
    assert client.delete(f"/todos/{todo_id}").status_code == 404
'''


class ScriptedRunner:
    """Emits fixed but valid stage outputs and logs every input it receives."""

    def __init__(self, log_path: str) -> None:
        self.log_path = Path(log_path)
        try:
            stored = json.loads(self.log_path.read_text(encoding="utf-8"))
            self.calls: list[dict[str, object]] = stored if isinstance(stored, list) else []
        except (OSError, ValueError):
            self.calls = []
        self.review_calls = 0

    def _record(self, stage: str, **inputs: str) -> None:
        self.calls.append({"stage": stage, "inputs": inputs})
        self.log_path.write_text(json.dumps(self.calls, indent=2), encoding="utf-8")

    def requirements(self, objective: str) -> RequirementsOutput:
        self._record("requirements", objective=objective)
        return RequirementsOutput(
            summary="Todo REST API",
            functional_requirements=["Create, read, update, and delete todos"],
            acceptance_criteria=[
                "GET /todos returns 200",
                "GET /todos/{id} returns 404 for unknown ids",
                "POST /todos validates titles with 422",
            ],
        )

    def design(self, objective: str, requirements: str) -> DesignOutput:
        self._record("design", objective=objective, requirements=requirements)
        return DesignOutput(
            summary="In-memory FastAPI Todo service",
            endpoints=[
                ApiEndpoint(
                    method="GET", path="/todos", description="list todos", success_status=200
                ),
                ApiEndpoint(
                    method="GET",
                    path="/todos/{id}",
                    description="get todo",
                    success_status=200,
                    error_statuses=[404],
                ),
                ApiEndpoint(
                    method="POST",
                    path="/todos",
                    description="create todo",
                    success_status=201,
                    error_statuses=[422],
                ),
                ApiEndpoint(
                    method="PUT",
                    path="/todos/{id}",
                    description="update todo",
                    success_status=200,
                    error_statuses=[404, 422],
                ),
                ApiEndpoint(
                    method="DELETE",
                    path="/todos/{id}",
                    description="delete todo",
                    success_status=204,
                    error_statuses=[404],
                ),
            ],
            data_models=["Todo(id, title, completed)"],
            error_handling=["404 for unknown ids", "422 for invalid titles"],
        )

    def implementation(self, objective: str, requirements: str, design: str) -> ImplementationOutput:
        self._record(
            "implementation", objective=objective, requirements=requirements, design=design
        )
        return ImplementationOutput(
            summary="Single-module FastAPI app",
            files=[SourceFile(path="main.py", content=APP_SOURCE)],
        )

    def tests(
        self, objective: str, requirements: str, design: str, implementation: str
    ) -> GeneratedTestsOutput:
        self._record("tests", requirements=requirements, implementation=implementation)
        return GeneratedTestsOutput(
            files=[SourceFile(path="test_main.py", content=APP_TEST)],
            covered_acceptance_criteria=[
                "GET /todos returns 200",
                "GET /todos/{id} returns 404",
                "POST /todos returns 422 for invalid titles",
            ],
        )

    def repair(
        self,
        objective: str,
        requirements: str,
        design: str,
        implementation: str,
        failure_evidence: str,
    ) -> RepairOutput:
        self._record("repair", failure_evidence=failure_evidence)
        return RepairOutput(
            root_cause="fixture repair", files=[SourceFile(path="main.py", content=APP_SOURCE)]
        )

    def review(
        self, requirements: str, design: str, implementation: str, tests: str
    ) -> ReviewOutput:
        self._record("review", implementation=implementation, tests=tests)
        self.review_calls += 1
        return ReviewOutput(summary="No blocking findings", findings=[])
