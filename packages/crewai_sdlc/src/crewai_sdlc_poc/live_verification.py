import os
from collections.abc import Mapping

PROVIDER_CREDENTIALS = (
    "OPENAI_API_KEY",
    "ANTHROPIC_API_KEY",
    "GOOGLE_API_KEY",
    "GEMINI_API_KEY",
    "AZURE_OPENAI_API_KEY",
    "GROQ_API_KEY",
    "MISTRAL_API_KEY",
)


def live_crewai_configured(
    *,
    environ: Mapping[str, str] | None = None,
) -> bool:
    environment = environ if environ is not None else os.environ
    if environment.get("CREWAI_LIVE_TEST", "").strip().lower() != "true":
        return False
    model = environment.get("MODEL", "").strip()
    if not model:
        return False
    return any(environment.get(name, "").strip() for name in PROVIDER_CREDENTIALS)
