"""Trace boundary around CrewAI Flow kickoff for the SDLC workflow."""

import logging
from collections.abc import Callable
from typing import TypeVar

from langfuse import Langfuse, propagate_attributes

from crewai_sdlc_poc.tracing import DEFAULT_ENVIRONMENT, LangfuseConfig, flush_langfuse

SPAN_NAME = "crewai-sdlc-run"

logger = logging.getLogger(__name__)

T = TypeVar("T")


def trace_kickoff(
    client: Langfuse,
    workflow_id: str,
    kickoff: Callable[[], T],
    *,
    environment: str = DEFAULT_ENVIRONMENT,
) -> T:
    """Run ``kickoff`` inside a ``crewai-sdlc-run`` observation and flush afterwards.

    Only the workflow ID and environment are attached to the trace; the kickoff
    payload and result are deliberately kept out of trace metadata. The kickoff
    runs exactly once and its result or exception is passed through unchanged, so
    approval and retry behavior stay with the flow.
    """
    metadata = {"workflow_id": workflow_id, "environment": environment}
    try:
        with (
            client.start_as_current_observation(name=SPAN_NAME, as_type="span"),
            propagate_attributes(metadata=metadata, environment=environment),
        ):
            return kickoff()
    finally:
        _flush_quietly(client)


def run_traced_kickoff(
    client: Langfuse,
    config: LangfuseConfig,
    workflow_id: str,
    kickoff: Callable[[], T],
) -> T:
    """Trace a kickoff using the environment from the Langfuse configuration."""
    return trace_kickoff(client, workflow_id, kickoff, environment=config.environment)


def _flush_quietly(client: Langfuse) -> None:
    # A tracing failure must not replace the kickoff outcome or its exception.
    try:
        flush_langfuse(client)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Langfuse flush failed: %s", type(exc).__name__)
