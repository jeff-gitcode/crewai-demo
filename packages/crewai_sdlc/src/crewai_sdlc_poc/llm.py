"""Optional real-LLM factory for the SDLC workflow."""

import os

from crewai import LLM

GO_OPENAI_BASE_URL = "https://opencode.ai/inference/go/openai/v1"
# Use a non-reasoning model: hy4-flash repeatedly exhausted the 65,536-token
# output budget on reasoning tokens for structured stage outputs, returning no
# parseable content. deepseek-v4.1-flash is a non-reasoning Go model.
DEFAULT_MODEL = "deepseek-v4.1-flash"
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
        # CrewAI stores `reasoning_effort` as a direct field but does not forward
        # it to the OpenAI-compatible Go endpoint. It does forward `extra_body`
        # (via `additional_params` -> `chat.completions.create(**params)`), which
        # the endpoint honours. Keep the direct field for providers that use it,
        # but forward through extra_body so the Go endpoint actually applies it.
        reasoning_effort="low",
        extra_body={"reasoning_effort": "low"},
    )
