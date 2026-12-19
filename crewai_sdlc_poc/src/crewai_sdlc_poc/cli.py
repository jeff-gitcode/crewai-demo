"""CLI wiring that initializes tracing before a traced kickoff."""

from collections.abc import Callable
from typing import TypeVar

from crewai_sdlc_poc.flows.sdlc_flow import run_traced_kickoff
from crewai_sdlc_poc.tracing import LangfuseConfig, initialize_langfuse

T = TypeVar("T")


def trace_cli_kickoff(config: LangfuseConfig, workflow_id: str, kickoff: Callable[[], T]) -> T:
    """Initialize Langfuse, then run ``kickoff`` traced and flush before returning.

    Initialization happens before ``kickoff`` so CrewAI spans are captured.
    """
    client = initialize_langfuse(config)
    return run_traced_kickoff(client, config, workflow_id, kickoff)
