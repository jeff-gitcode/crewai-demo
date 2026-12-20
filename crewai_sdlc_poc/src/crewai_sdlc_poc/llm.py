"""Optional real-LLM factory for the SDLC workflow."""

import os

from crewai import LLM

GO_OPENAI_BASE_URL = "https://opencode.ai/inference/go/openai/v1"
DEFAULT_MODEL = "hy4-flash"
SESSION_HEADER = "crewai-sdlc-e2e"


def build_llm() -> LLM | None:
    """Return a CrewAI LLM backed by OpenCode Console Go, or None when unconfigured."""
    key = os.getenv("OPENCODE_API_KEY", "").strip()
    if not key:
        return None
    model = os.getenv("MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL
    model = model.removeprefix("opencode-go/").removeprefix("openai/")
    return LLM(
        model=f"openai/{model}",
        api_key=key,
        base_url=GO_OPENAI_BASE_URL,
        extra_headers={
            "x-opencode-session": SESSION_HEADER,
            "User-Agent": "crewai-sdlc-poc/1.0",
        },
        temperature=0,
        reasoning_effort="low",
    )
