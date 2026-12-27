"""Provider-free smoke run that proves a ``crewai-sdlc-run`` trace reaches Langfuse.

Run with ``python -m crewai_sdlc_poc.smoke_tracing``. The run reads the local
``.env``, checks Langfuse HTTP readiness and authentication, runs a minimal CrewAI
Flow that makes no LLM provider call inside the shared trace boundary, flushes, and
confirms the trace is visible through the Langfuse API. Apart from CrewAI's own Flow
console output, it prints status lines only; credentials and key values are never
written to the output.
"""

import argparse
import http.client
import sys
import time
import urllib.request
import uuid
from collections.abc import Callable, Sequence
from pathlib import Path
from urllib.parse import urlparse

from crewai.flow.flow import Flow, start
from dotenv import load_dotenv
from langfuse import Langfuse

from crewai_sdlc_poc.cli import trace_cli_kickoff
from crewai_sdlc_poc.flows.sdlc_flow import SPAN_NAME
from crewai_sdlc_poc.tracing import (
    LangfuseConfig,
    LangfuseConfigError,
    flush_langfuse,
    initialize_langfuse,
    load_langfuse_config,
)

HEALTH_PATH = "/api/public/health"
PROJECT_ENV_FILE = Path(__file__).resolve().parents[2] / ".env"

TRACE_POLL_ATTEMPTS = 15
TRACE_POLL_DELAY_SECONDS = 2.0

PROVIDER_FREE_RESULT = "provider-free"


class ProviderFreeFlow(Flow):
    """Minimal CrewAI Flow: one start method, no agent, task, or LLM provider call."""

    @start()
    def provider_free(self) -> str:
        return PROVIDER_FREE_RESULT


def load_local_env(path: Path | None = None) -> bool:
    """Load the first existing ``.env`` without overriding variables already set."""
    candidates = [path] if path is not None else [PROJECT_ENV_FILE, Path.cwd() / ".env"]
    for candidate in candidates:
        if candidate.is_file():
            return load_dotenv(candidate)
    return False


def check_http_ready(
    base_url: str,
    *,
    timeout: float = 5.0,
    urlopen: Callable[..., http.client.HTTPResponse] = urllib.request.urlopen,
) -> bool:
    """Return True when the Langfuse health endpoint answers HTTP 200."""
    if urlparse(base_url).scheme not in ("http", "https"):
        return False
    try:
        with urlopen(f"{base_url}{HEALTH_PATH}", timeout=timeout) as response:
            return response.status == 200
    except (OSError, http.client.HTTPException, ValueError):
        return False


def check_auth(client: Langfuse) -> bool:
    """Return True when Langfuse accepts the configured credentials."""
    try:
        return bool(client.auth_check())
    except Exception:  # noqa: BLE001
        return False


def provider_free_kickoff(client: Langfuse) -> str | None:
    """Run the provider-free Flow and return the active trace ID.

    Returning the trace ID lets the caller confirm that exact trace.
    """
    result = ProviderFreeFlow(tracing=False).kickoff()
    if result != PROVIDER_FREE_RESULT:
        raise RuntimeError("provider-free flow did not complete")
    return client.get_current_trace_id()


def wait_for_trace(
    client: Langfuse,
    trace_id: str,
    workflow_id: str,
    *,
    attempts: int = TRACE_POLL_ATTEMPTS,
    delay: float = TRACE_POLL_DELAY_SECONDS,
    sleep: Callable[[float], None] = time.sleep,
) -> bool:
    """Poll until the named trace for this workflow is queryable; ingestion is asynchronous."""
    for attempt in range(attempts):
        if _is_smoke_trace(client, trace_id, workflow_id):
            return True
        if attempt < attempts - 1:
            sleep(delay)
    return False


def _is_smoke_trace(client: Langfuse, trace_id: str, workflow_id: str) -> bool:
    # Langfuse v4 events_only deployments reject the legacy trace endpoints, so the
    # trace is confirmed through its root observation instead.
    try:
        response = client.api.observations.get_many(
            trace_id=trace_id,
            name=SPAN_NAME,
            is_root_observation=True,
            fields="core,basic,metadata",
            limit=2,
        )
    except Exception:  # noqa: BLE001
        return False
    matches = [
        observation
        for observation in response.data
        if isinstance(observation.metadata, dict)
        and observation.metadata.get("workflow_id") == workflow_id
    ]
    return len(matches) == 1


def _project_name(client: Langfuse) -> str:
    try:
        return client.api.projects.get().data[0].name
    except Exception:  # noqa: BLE001
        return "unknown"


def run_smoke(
    config: LangfuseConfig,
    *,
    workflow_id: str | None = None,
    emit: Callable[[str], None] = print,
) -> bool:
    """Run the smoke trace, emitting one status line per stage; True when every stage passed."""
    workflow_id = workflow_id or f"smoke-{uuid.uuid4().hex[:12]}"

    if not check_http_ready(config.base_url):
        emit("langfuse http: FAIL (health endpoint not ready)")
        return False
    emit("langfuse http: ok")

    client = initialize_langfuse(config)
    if not check_auth(client):
        emit("langfuse auth: FAIL (auth_check rejected)")
        return False
    emit("langfuse auth: ok")

    try:
        trace_id = trace_cli_kickoff(config, workflow_id, lambda: provider_free_kickoff(client))
    except Exception as exc:  # noqa: BLE001
        emit(f"smoke run: FAIL ({type(exc).__name__})")
        return False
    if not trace_id:
        emit("smoke run: FAIL (no active trace id)")
        return False
    emit(f"smoke run: ok (span={SPAN_NAME}, workflow_id={workflow_id}, provider_calls=none)")

    try:
        flush_langfuse(client)
    except Exception as exc:  # noqa: BLE001
        emit(f"langfuse flush: FAIL ({type(exc).__name__})")
        return False
    emit("langfuse flush: ok")

    if not wait_for_trace(client, trace_id, workflow_id):
        emit(f"langfuse trace: FAIL (trace_id={trace_id} not visible)")
        return False
    emit(f"langfuse trace: visible (trace_id={trace_id}, project={_project_name(client)})")
    return True


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--workflow-id", help="workflow ID to attach to the trace")
    parser.add_argument("--env-file", type=Path, help="path to the .env file to load")
    args = parser.parse_args(argv)

    if not load_local_env(args.env_file):
        print("local env: no .env values loaded; using the process environment")
    try:
        config = load_langfuse_config()
    except LangfuseConfigError as exc:
        print(f"langfuse config: FAIL ({exc})")
        return 1

    return 0 if run_smoke(config, workflow_id=args.workflow_id) else 1


if __name__ == "__main__":
    sys.exit(main())
