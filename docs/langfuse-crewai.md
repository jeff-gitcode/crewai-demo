# Langfuse Observability for CrewAI

## Purpose

Trace CrewAI agents, tasks, LLM calls, tool calls, timings, inputs, and outputs in the local Langfuse instance.

## Local services

- Langfuse UI: http://localhost:3000
- Langfuse project: `CrewAI Demo` (project ID `crewai-demo`)
- Langfuse host: `http://localhost:3000`
- Langfuse stack: Docker Compose in `D:\dev\langfuse`
- Docker runtime: Kiri (Docker context `kiri`)

## Environment

Create or update the git-ignored `crewai_sdlc_poc\.env` (placeholder: `crewai_sdlc_poc\.env.example`):

```dotenv
LANGFUSE_PUBLIC_KEY=
LANGFUSE_SECRET_KEY=
LANGFUSE_BASE_URL=http://localhost:3000
LANGFUSE_TRACING_ENVIRONMENT=local
```

| Variable | Required | Default | Purpose |
| --- | --- | --- | --- |
| `LANGFUSE_PUBLIC_KEY` | yes | none | Project public key |
| `LANGFUSE_SECRET_KEY` | yes | none | Project secret key |
| `LANGFUSE_BASE_URL` | no | `http://localhost:3000` | Langfuse host |
| `LANGFUSE_TRACING_ENVIRONMENT` | no | `local` | Environment attached to traces |

Missing keys fail clearly with the variable name; values are never printed. Do not commit real keys.

The Langfuse server reads its own project initialization variables from `D:\dev\langfuse\.env`: `LANGFUSE_INIT_PROJECT_ID`, `LANGFUSE_INIT_PROJECT_NAME`, `LANGFUSE_INIT_PROJECT_PUBLIC_KEY`, and `LANGFUSE_INIT_PROJECT_SECRET_KEY`. The two key values must match the client keys above.

## Dependencies

The tracing dependencies are declared in `crewai_sdlc_poc\pyproject.toml` (`langfuse>=4,<5`, `openinference-instrumentation-crewai`, `opentelemetry-sdk`, `opentelemetry-exporter-otlp-proto-http`, `python-dotenv`) next to `crewai==1.15.54`. Install the project with its dev extras:

```powershell
python -m pip install -e "crewai_sdlc_poc[dev]"
```

Verified versions: `langfuse` 4.18.0, `openinference-instrumentation-crewai` 1.1.34, `opentelemetry-sdk` 1.46.2.

## Instrumentation

`crewai_sdlc_poc.tracing.initialize_langfuse(config)` creates the Langfuse client and then instruments CrewAI once per process with `CrewAIInstrumentor().instrument(skip_dep_check=True, use_event_listener=True)`. The event listener is the CrewAI 1.x path: Flow, method, crew, task, agent, LLM, and tool spans come from CrewAI's own events. Call it before any CrewAI object executes so its spans are captured. `crewai_sdlc_poc.cli.trace_cli_kickoff(config, workflow_id, kickoff)` initializes tracing and runs the kickoff inside a `crewai-sdlc-run` observation:

```python
from crewai_sdlc_poc.cli import trace_cli_kickoff
from crewai_sdlc_poc.tracing import load_langfuse_config

config = load_langfuse_config()
result = trace_cli_kickoff(config, workflow_id, lambda: flow.kickoff())
```

- The trace name is `crewai-sdlc-run`.
- Only `workflow_id` and `environment` are attached to the trace. Kickoff payloads, results, and credentials are not attached.
- The kickoff runs exactly once; its result or exception passes through unchanged.
- Spans are flushed when the kickoff returns. A flush failure is logged by exception type only and does not replace the kickoff outcome.

For a Flow, pass `flow.kickoff` (or a lambda around it) as the kickoff.

## Smoke trace

Run from the repository's `crewai_sdlc_poc` directory with the project installed:

```powershell
python -m crewai_sdlc_poc.smoke_tracing
```

The smoke run loads the local `.env` (process variables win), then reports one status line per stage and exits non-zero on the first failure:

1. `langfuse http`: `GET /api/public/health` returns HTTP 200.
2. `langfuse auth`: `auth_check()` accepts the configured keys.
3. `smoke run`: a minimal provider-free CrewAI Flow (`ProviderFreeFlow`, one `@start` method) runs inside the `crewai-sdlc-run` trace. It runs no agent, task, or LLM call, so no provider credential is needed. CrewAI's own cloud tracing is switched off for this Flow, and CrewAI prints its Flow console panels.
4. `langfuse flush`: the explicit flush succeeds.
5. `langfuse trace`: the root observation named `crewai-sdlc-run` for this workflow is queryable, and the project name is reported.

Optional flags: `--workflow-id` and `--env-file`. Apart from CrewAI's Flow console panels, the output is status lines only and never contains credentials or key values. Missing configuration failures name the missing environment variable only.

## Verify

1. Start Langfuse:
   ```powershell
   Set-Location D:\dev\langfuse
   docker compose up -d
   ```
2. Check health:
   ```powershell
   curl.exe -s -o NUL -w "%{http_code}" http://localhost:3000/api/public/health
   ```
   Expect `200`.
3. Run the smoke trace (see above) and expect every stage to report `ok` or `visible`.
4. Open http://localhost:3000 and select `CrewAI Demo`.
5. Open **Tracing → Traces** and confirm one `crewai-sdlc-run` trace for the smoke workflow ID with environment `local`.
6. Run the tests and lint from `crewai_sdlc_poc`:
   ```powershell
   python -m pytest -q --basetemp=.pytest-tmp
   python -m ruff check src tests
   ```
7. Confirm the Flow observations appear under the trace: the smoke trace holds the root `crewai-sdlc-run` span plus `ProviderFreeFlow.kickoff` and `ProviderFreeFlow.provider_free`. For an LLM-backed run, additionally confirm agent, task, and LLM observations appear under the trace.

The Langfuse integration uses OpenTelemetry spans, so call `flush_langfuse(client)` (or use `trace_cli_kickoff`) in scripts and tests before process exit; short-lived processes can otherwise exit before spans are exported.

The trace boundary is currently exercised by the provider-free Flow smoke module. The SDLC Flow or a CLI runner must call `trace_cli_kickoff` around its kickoff to produce an instrumented application trace.

This local Langfuse is a v4 `events_only` deployment where `/api/public/traces` returns 404. The smoke check therefore confirms the trace through the root observation (`observations.get_many`) instead of the legacy trace endpoints.

## Evidence

Recorded verification results are in [release-and-observability-langfuse-crewai.md](release-and-observability-langfuse-crewai.md).
