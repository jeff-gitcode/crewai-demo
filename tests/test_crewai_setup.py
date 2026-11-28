from crewai_app.config import CrewAIStatus, get_status


def test_crewai_configuration_can_be_inspected_without_secrets(monkeypatch):
    for key in (
        "MODEL",
        "CREWAI_MODEL",
        "OPENAI_API_KEY",
        "ANTHROPIC_API_KEY",
        "GOOGLE_API_KEY",
        "GEMINI_API_KEY",
    ):
        monkeypatch.delenv(key, raising=False)

    status = get_status()

    assert status.installed_version
    assert status.model is None
    assert status.configured_providers == ()
    assert status.ready_for_llm_run is False


def test_crewai_status_requires_model_and_provider(monkeypatch):
    monkeypatch.setenv("MODEL", "openai/model")
    monkeypatch.setenv("OPENAI_API_KEY", "configured-only")
    status = get_status()

    assert status.ready_for_llm_run is True
    assert status.configured_providers == ("OPENAI_API_KEY",)


def test_crewai_status_rejects_mismatched_provider(monkeypatch):
    monkeypatch.setenv("MODEL", "anthropic/model")
    monkeypatch.setenv("OPENAI_API_KEY", "configured-only")
    assert get_status().ready_for_llm_run is False


def test_crewai_status_does_not_store_secret_values():
    status = CrewAIStatus(
        installed_version="1.15.45",
        model="openai/model",
        configured_providers=("OPENAI_API_KEY",),
    )
    assert "sk-" not in repr(status)
