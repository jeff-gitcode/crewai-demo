"""Langfuse tracing configuration for the CrewAI SDLC workflow."""

import os
from collections.abc import Mapping
from dataclasses import dataclass, field

DEFAULT_BASE_URL = "http://localhost:3000"
DEFAULT_ENVIRONMENT = "local"

PUBLIC_KEY_VAR = "LANGFUSE_PUBLIC_KEY"
SECRET_KEY_VAR = "LANGFUSE_SECRET_KEY"
BASE_URL_VAR = "LANGFUSE_BASE_URL"
ENVIRONMENT_VAR = "LANGFUSE_TRACING_ENVIRONMENT"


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


def build_trace_metadata(config: LangfuseConfig, workflow_id: str) -> dict[str, str]:
    """Return trace metadata that never carries credentials."""
    return {"workflow_id": workflow_id, "environment": config.environment}
