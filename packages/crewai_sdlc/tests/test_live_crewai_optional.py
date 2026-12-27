import os

import pytest

from crewai_sdlc_poc.live_verification import live_crewai_configured


def test_live_crewai_config_requires_explicit_opt_in(monkeypatch):
    monkeypatch.delenv("CREWAI_LIVE_TEST", raising=False)
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    assert live_crewai_configured(environ=os.environ) is False


def test_live_crewai_config_requires_provider_credentials(monkeypatch):
    monkeypatch.setenv("CREWAI_LIVE_TEST", "true")
    monkeypatch.setenv("MODEL", "openai/gpt-4o-mini")
    for name in (
        "OPENAI_API_KEY",
        "ANTHROPIC_API_KEY",
        "GOOGLE_API_KEY",
        "GEMINI_API_KEY",
        "AZURE_OPENAI_API_KEY",
        "GROQ_API_KEY",
        "MISTRAL_API_KEY",
    ):
        monkeypatch.delenv(name, raising=False)
    assert live_crewai_configured(environ=os.environ) is False


def test_live_crewai_config_accepts_opt_in_with_provider_credential(monkeypatch):
    monkeypatch.setenv("CREWAI_LIVE_TEST", "true")
    monkeypatch.setenv("MODEL", "openai/gpt-4o-mini")
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    assert live_crewai_configured(environ=os.environ) is True


@pytest.mark.live_crewai
def test_live_crewai_optional_kickoff(monkeypatch):
    if os.getenv("CREWAI_LIVE_TEST", "").lower() != "true":
        pytest.skip("Set CREWAI_LIVE_TEST=true and a provider credential to run")
    if not live_crewai_configured(environ=os.environ):
        pytest.skip("No live provider credential configured")

    from crewai import Agent, Crew, Task

    model = os.getenv("MODEL", "openai/gpt-4o-mini")
    agent = Agent(
        role="Live verification",
        goal="Return exactly OK",
        backstory="Use the configured provider for a bounded smoke test.",
        llm=model,
    )
    task = Task(
        description="Reply with exactly: OK",
        expected_output="OK",
        agent=agent,
    )
    result = Crew(agents=[agent], tasks=[task], verbose=False).kickoff()
    assert "OK" in str(result)
