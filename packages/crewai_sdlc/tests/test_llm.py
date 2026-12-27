import pytest

from crewai_sdlc_poc.llm import (
    DEFAULT_MODEL,
    GO_OPENAI_BASE_URL,
    SESSION_HEADER,
    build_llm,
)


def test_build_llm_returns_none_without_key(monkeypatch):
    monkeypatch.delenv("OPENCODE_API_KEY", raising=False)
    assert build_llm() is None


def test_build_llm_uses_go_endpoint_and_default_model(monkeypatch):
    monkeypatch.setenv("OPENCODE_API_KEY", "test-key")
    monkeypatch.delenv("MODEL", raising=False)
    llm = build_llm()
    assert llm is not None
    assert llm.model == "deepseek-v4.1-flash"
    assert llm.model == DEFAULT_MODEL
    assert llm.base_url == GO_OPENAI_BASE_URL
    assert llm.additional_params["extra_headers"]["x-opencode-session"] == SESSION_HEADER
    assert llm.additional_params["extra_headers"]["User-Agent"] == "crewai-sdlc-poc/1.0"
    assert llm.temperature == 0
    assert llm.reasoning_effort == "low"
    # The Go endpoint only sees reasoning_effort through extra_body, which CrewAI
    # forwards via additional_params to chat.completions.create(**params).
    assert llm.additional_params["extra_body"]["reasoning_effort"] == "low"


@pytest.mark.parametrize("model", ["opencode-go/deepseek-v4.1-flash", "openai/deepseek-v4.1-flash"])
def test_build_llm_strips_provider_prefixes_from_model(monkeypatch, model):
    monkeypatch.setenv("OPENCODE_API_KEY", "test-key")
    monkeypatch.setenv("MODEL", model)
    llm = build_llm()
    assert llm is not None
    assert llm.model == "deepseek-v4.1-flash"
