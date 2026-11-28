import json
import uuid
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def client():
    with TestClient(create_app()) as test_client:
        yield test_client


def test_todo_lifecycle_and_partial_updates(client):
    assert client.get("/todos").json() == []
    created = client.post("/todos", json={"title": "Write tests"})
    assert created.status_code == 201
    todo = created.json()
    assert todo == {"id": 1, "title": "Write tests", "completed": False}
    assert client.get("/todos").json() == [todo]
    assert client.get("/todos/1").json() == todo

    updated = client.patch("/todos/1", json={"completed": True})
    assert updated.status_code == 200
    assert updated.json() == {"id": 1, "title": "Write tests", "completed": True}

    deleted = client.delete("/todos/1")
    assert deleted.status_code == 204
    assert deleted.content == b""
    for method in ("get", "delete"):
        assert getattr(client, method)("/todos/1").status_code == 404
    assert client.patch("/todos/1", json={"title": "Missing"}).status_code == 404


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"title": ""},
        {"title": "  "},
        {"title": None},
        {"title": 123},
        {"title": "Valid", "completed": None},
        {"title": "Valid", "completed": "false"},
        {"title": "Valid", "extra": 1},
    ],
)
def test_invalid_create(client, payload):
    assert client.post("/todos", json=payload).status_code == 422


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"title": ""},
        {"title": "  "},
        {"title": None},
        {"completed": None},
        {"completed": 1},
        {"extra": 1},
    ],
)
def test_invalid_patch(client, payload):
    client.post("/todos", json={"title": "Valid"})
    assert client.patch("/todos/1", json=payload).status_code == 422
    assert client.get("/todos/1").json()["title"] == "Valid"


def test_application_instances_have_independent_memory(client):
    client.post("/todos", json={"title": "Transient"})
    with TestClient(create_app()) as restarted:
        assert restarted.get("/todos").json() == []


def test_openapi_exposes_todo_routes(client):
    schema = client.get("/openapi.json").json()
    assert "/todos" in schema["paths"]
    update = schema["components"]["schemas"]["TodoUpdate"]
    assert update["minProperties"] == 1
    assert update["properties"]["title"]["type"] == "string"
    assert update["properties"]["completed"]["type"] == "boolean"


def test_health_and_request_id_logging(client):
    with patch("app.main.logger.info") as log:
        response = client.get("/health?secret=do-not-log")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    request_id = response.headers["x-request-id"]
    assert str(uuid.UUID(request_id)) == request_id
    event = json.loads(log.call_args.args[0])
    assert event["event"] == "request"
    assert event["request_id"] == request_id
    assert event["status"] == 200
    assert "secret" not in json.dumps(event)


def test_client_request_id_is_not_trusted(client):
    response = client.get("/health", headers={"X-Request-ID": "untrusted"})
    assert response.headers["x-request-id"] != "untrusted"
