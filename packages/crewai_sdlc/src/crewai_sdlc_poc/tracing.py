"""Langfuse tracing configuration and setup for the CrewAI SDLC workflow."""

import os
import threading
from collections.abc import Mapping
from dataclasses import dataclass, field

from langfuse import Langfuse, get_client
from openinference.instrumentation.crewai import CrewAIInstrumentor

DEFAULT_BASE_URL = "http://localhost:3000"
DEFAULT_ENVIRONMENT = "local"

PUBLIC_KEY_VAR = "LANGFUSE_PUBLIC_KEY"
SECRET_KEY_VAR = "LANGFUSE_SECRET_KEY"
BASE_URL_VAR = "LANGFUSE_BASE_URL"
ENVIRONMENT_VAR = "LANGFUSE_TRACING_ENVIRONMENT"

_instrument_lock = threading.Lock()
_instrumented = False


class LangfuseConfigError(ValueError):
    """Raised when the Langfuse tracing configuration is incomplete."""


@dataclass(frozen=True)
class LangfuseConfig:
    base_url: str
    public_key: str = field(repr=False)
    secret_key: str = field(repr=False)
    environment: str


def load_langfuse_config(env: Mapping[str, str] | None = None) -> LangfuseConfig:
    """Build a validated Langfuse configuration from environment variables."""
    source = os.environ if env is None else env

    def read(name: str) -> str:
        return (source.get(name) or "").strip()

    missing = [name for name in (PUBLIC_KEY_VAR, SECRET_KEY_VAR) if not read(name)]
    if missing:
        raise LangfuseConfigError(
            f"missing required Langfuse credentials: {', '.join(missing)}"
        )

    return LangfuseConfig(
        base_url=(read(BASE_URL_VAR) or DEFAULT_BASE_URL).rstrip("/"),
        public_key=read(PUBLIC_KEY_VAR),
        secret_key=read(SECRET_KEY_VAR),
        environment=read(ENVIRONMENT_VAR) or DEFAULT_ENVIRONMENT,
    )


def initialize_langfuse(config: LangfuseConfig) -> Langfuse:
    """Configure Langfuse and instrument CrewAI once per process.

    Call this before any CrewAI object executes so its spans are captured.
    Authentication is not verified here; callers that need that check run it
    explicitly on the returned client.
    """
    global _instrumented

    os.environ[PUBLIC_KEY_VAR] = config.public_key
    os.environ[SECRET_KEY_VAR] = config.secret_key
    os.environ[BASE_URL_VAR] = config.base_url
    os.environ[ENVIRONMENT_VAR] = config.environment

    # The client must exist first so its tracer provider receives the CrewAI spans.
    client = get_client()
    with _instrument_lock:
        if not _instrumented:
            # The event listener is the CrewAI 1.x integration path. crewai is pinned in
            # pyproject, so skip the dependency check, which would otherwise log and
            # silently leave CrewAI uninstrumented on a version-metadata mismatch.
            CrewAIInstrumentor().instrument(skip_dep_check=True, use_event_listener=True)
            _instrumented = True
    return client


def flush_langfuse(langfuse: Langfuse | None = None) -> None:
    """Flush pending traces; call before the process exits."""
    client = get_client() if langfuse is None else langfuse
    client.flush()
