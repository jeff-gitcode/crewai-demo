import pytest
from fastapi.testclient import TestClient

from crewai_sdlc_poc.generated_todo_app.fallback import (
    PROVIDER_CREDENTIAL_ENV_VARS,
    provider_credentials_configured,
    select_todo_app,
)
from crewai_sdlc_poc.generated_todo_app.main import app, create_app
from crewai_sdlc_poc.policies.retry_policy import decide_repair
from crewai_sdlc_poc.tools.sandbox_tools import SandboxResult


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


def test_task7_repair_success_on_attempt_two():
    failed_validation = SandboxResult(
        exit_code=1,
        stdout="1 failed",
        stderr="AssertionError: POST /todos expected 201",
        duration=0.1,
        timestamp="2026-12-19T20:03:40+11:00",
    )

    first = decide_repair(failed_validation, retry_count=0)
    repaired = decide_repair(
        SandboxResult(
            exit_code=0,
            stdout="17 passed",
            stderr="",
            duration=0.1,
            timestamp="2026-12-19T20:03:41+11:00",
        ),
        retry_count=1,
    )

    assert first.action == "repair"
    assert "POST /todos expected 201" in first.evidence
    assert repaired.action == "complete"
    assert repaired.retry_count == 1


def test_task7_repair_exhaustion_preserves_evidence():
    final_failure = SandboxResult(
        exit_code=1,
        stdout="pytest: 1 failed",
        stderr="AssertionError: Todo not found",
        duration=0.1,
        timestamp="2026-12-19T20:03:42+11:00",
    )

    escalated = decide_repair(final_failure, retry_count=3)

    assert escalated.action == "escalate"
    assert escalated.retry_count == 3
    assert "pytest: 1 failed" in escalated.evidence
    assert "AssertionError: Todo not found" in escalated.evidence


def test_task7_selects_fallback_when_provider_credentials_are_absent(monkeypatch):
    for variable in PROVIDER_CREDENTIAL_ENV_VARS:
        monkeypatch.delenv(variable, raising=False)

    selected = select_todo_app()

    assert provider_credentials_configured() is False
    assert selected.title == "Generated Todo API"
    with TestClient(selected) as client:
        assert client.get("/todos").status_code == 200


def test_task7_configured_credentials_use_deterministic_llm_factory(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-only-key")

    selected_by_llm = select_todo_app(llm_app_factory=lambda: {"mode": "llm-configured"})

    assert provider_credentials_configured() is True
    assert selected_by_llm == {"mode": "llm-configured"}


def test_task7_create_app_with_no_credentials_and_no_factory_returns_fallback(monkeypatch):
    for variable in PROVIDER_CREDENTIAL_ENV_VARS:
        monkeypatch.delenv(variable, raising=False)

    selected = create_app()

    assert selected.title == "Generated Todo API"


def test_task7_create_app_with_configured_credentials_uses_injected_factory(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-only-key")

    provider_app = type("ProviderBackedApp", (), {"title": "Provider-backed Todo API"})()

    def provider_factory():
        return provider_app

    selected = create_app(llm_app_factory=provider_factory)

    assert selected is provider_app
    assert selected.title == "Provider-backed Todo API"
    assert selected.title != "Generated Todo API"


def test_task7_create_app_with_configured_credentials_and_no_factory_returns_fallback(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "test-only-key")

    selected = create_app()

    assert selected.title == "Generated Todo API"
