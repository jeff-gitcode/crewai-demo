import pytest
from fastapi.testclient import TestClient

from app.main import app, create_app


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def test_health(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.headers["X-Request-ID"]


def test_list_todos_starts_empty(client):
    response = client.get("/todos")

    assert response.status_code == 200
    assert response.json() == []


def test_create_and_get_todo(client):
    created = client.post("/todos", json={"title": "Write tests", "completed": False})

    assert created.status_code == 201
    todo = created.json()
    assert todo == {"id": 1, "title": "Write tests", "completed": False}
    assert client.get(f"/todos/{todo['id']}").json() == todo


def test_get_todo_returns_404_for_missing_id(client):
    response = client.get("/todos/999")

    assert response.status_code == 404
    assert response.json() == {"detail": "Todo not found"}


def test_update_todo(client):
    todo = client.post("/todos", json={"title": "Draft"}).json()

    updated = client.put(
        f"/todos/{todo['id']}",
        json={"title": "Draft and review", "completed": True},
    )

    assert updated.status_code == 200
    assert updated.json() == {
        "id": todo["id"],
        "title": "Draft and review",
        "completed": True,
    }


def test_update_missing_todo_returns_404(client):
    response = client.put("/todos/999", json={"title": "Missing", "completed": False})

    assert response.status_code == 404


def test_delete_todo(client):
    todo = client.post("/todos", json={"title": "Delete me"}).json()

    deleted = client.delete(f"/todos/{todo['id']}")

    assert deleted.status_code == 204
    assert deleted.content == b""
    assert client.get(f"/todos/{todo['id']}").status_code == 404


def test_delete_missing_todo_returns_404(client):
    response = client.delete("/todos/999")

    assert response.status_code == 404


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"title": ""},
        {"title": "   "},
        {"title": "x" * 201},
        {"title": "ok", "completed": "yes"},
        {"title": "ok", "extra": True},
    ],
)
def test_invalid_create_payload_returns_422(client, payload):
    response = client.post("/todos", json=payload)

    assert response.status_code == 422


def test_invalid_update_payload_returns_422(client):
    todo = client.post("/todos", json={"title": "Valid"}).json()

    response = client.put(f"/todos/{todo['id']}", json={"title": ""})

    assert response.status_code == 422


def test_startup_failure_raises(monkeypatch):
    monkeypatch.setenv("TODO_API_STARTUP_FAILURE", "simulated startup failure")

    with pytest.raises(RuntimeError, match="simulated startup failure"), TestClient(create_app()):
        pass
