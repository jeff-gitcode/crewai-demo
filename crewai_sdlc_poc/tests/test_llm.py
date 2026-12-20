from crewai_sdlc_poc.llm import build_llm


def test_build_llm_returns_none_without_key(monkeypatch):
    monkeypatch.delenv("OPENCODE_API_KEY", raising=False)
    assert build_llm() is None


def test_build_llm_uses_go_endpoint_and_hy4_flash(monkeypatch):
    monkeypatch.setenv("OPENCODE_API_KEY", "test-key")
    monkeypatch.delenv("MODEL", raising=False)
    llm = build_llm()
    assert llm is not None
    assert llm.model == "hy4-flash"
    assert llm.base_url == "https://opencode.ai/inference/go/openai/v1"
