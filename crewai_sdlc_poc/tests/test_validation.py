import pytest
from fastapi.testclient import TestClient

from crewai_sdlc_poc.generated_todo_app.main import app, create_app


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"title": ""},
        {"title": "ok", "completed": "not-a-boolean"},
        {"title": "ok", "unexpected": True},
    ],
)
def test_create_rejects_invalid_bodies(client, payload):
    response = client.post("/todos", json=payload)

    assert response.status_code == 422
    assert "detail" in response.json()


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"title": ""},
        {"title": "ok", "completed": "not-a-boolean"},
    ],
)
def test_put_rejects_invalid_bodies(client, payload):
    todo = client.post("/todos", json={"title": "Valid"}).json()

    response = client.put(f"/todos/{todo['id']}", json=payload)

    assert response.status_code == 422


def test_openapi_and_docs_are_available(client):
    assert client.get("/openapi.json").status_code == 200
    assert client.get("/docs").status_code == 200
    assert "/todos" in client.get("/openapi.json").json()["paths"]


def test_lifespan_runs_successfully(monkeypatch):
    monkeypatch.delenv("TODO_API_STARTUP_FAILURE", raising=False)
    startup_app = create_app()

    with TestClient(startup_app) as client:
        assert client.get("/todos").status_code == 200


def test_lifespan_failure_is_controlled(monkeypatch):
    monkeypatch.setenv("TODO_API_STARTUP_FAILURE", "database unavailable")
    startup_app = create_app()

    with (
        pytest.raises(RuntimeError, match="database unavailable"),
        TestClient(startup_app),
    ):
        pass
