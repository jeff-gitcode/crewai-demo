import pytest
from fastapi.testclient import TestClient

from crewai_sdlc_poc.generated_todo_app.main import app


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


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
