# Release and Observability: Langfuse for CrewAI

Release evidence for the Langfuse tracing added to the CrewAI SDLC POC. Setup and instrumentation details are in [langfuse-crewai.md](langfuse-crewai.md). This record contains no credentials, key values, or trace payload fields.

## Scope

- Environment: local only.
- Langfuse endpoint: `http://localhost:3000`
- Langfuse project: `CrewAI Demo` (project ID `crewai-demo`)
- Docker runtime: Kiri (Docker context `kiri`); Compose project in `D:\dev\langfuse`
- Trace name: `crewai-sdlc-run`
- Dependencies: `crewai` 1.15.54, `langfuse` 4.18.0 (`>=4,<5`), `openinference-instrumentation-crewai` 1.1.34, `opentelemetry-sdk` 1.46.2
- Instrumentation: `CrewAIInstrumentor().instrument(skip_dep_check=True, use_event_listener=True)`

## Environment variables

Names only; values are set locally and never committed.

| Where | Variables |
| --- | --- |
| `crewai_sdlc_poc\.env` (client) | `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_BASE_URL`, `LANGFUSE_TRACING_ENVIRONMENT` |
| `D:\dev\langfuse\.env` (server) | `LANGFUSE_INIT_PROJECT_ID`, `LANGFUSE_INIT_PROJECT_NAME`, `LANGFUSE_INIT_PROJECT_PUBLIC_KEY`, `LANGFUSE_INIT_PROJECT_SECRET_KEY` |

All `.env` files are git-ignored.

## Run command

From the `crewai_sdlc_poc` directory:

```powershell
python -m crewai_sdlc_poc.smoke_tracing
```

## Verification results

| Check | Result |
| --- | --- |
| Langfuse web and worker services (`docker compose ps`) | all up; services with health checks healthy |
| HTTP readiness (`GET /api/public/health`) | HTTP 200 |
| Authentication (`auth_check()`) | success |
| Smoke run | success: real provider-free CrewAI Flow (`ProviderFreeFlow`) in span `crewai-sdlc-run`, workflow `smoke-flow-verify`, `provider_calls=none` |
| Flush | success |
| Trace visibility | visible in project `CrewAI Demo` |
| Flow instrumentation | `ProviderFreeFlow.kickoff` and `ProviderFreeFlow.provider_free` observations are children of `crewai-sdlc-run` (checked through the observations API) |
| Test suite (`python -m pytest -q --basetemp=.pytest-tmp`) | 82 passed |
| Lint (`python -m ruff check src tests`) | clean |

Live smoke output (exit code 0), omitting CrewAI's Flow console panels:

```text
langfuse http: ok
langfuse auth: ok
smoke run: ok (span=crewai-sdlc-run, workflow_id=smoke-flow-verify, provider_calls=none)
langfuse flush: ok
langfuse trace: visible (trace_id=<redacted>, project=CrewAI Demo)
```

- Exactly one live provider-free Flow trace was produced and verified for workflow `smoke-flow-verify`: one root observation named `crewai-sdlc-run` with environment `local`, plus the two Flow observations above.
- The earlier smoke trace (workflow `smoke-9a109d93b26e`) came from a plain kickoff that ran no CrewAI code. It predates this Flow-based smoke and remains in the project only as superseded evidence.
- No LLM provider credential was used and no external LLM call was made.

## Observability signals

| Signal | Source | Healthy |
| --- | --- | --- |
| Service readiness | `GET /api/public/health` | HTTP 200 |
| Credential validity | `auth_check()` | accepted |
| Export | explicit flush after the kickoff | no failure |
| Trace arrival | root observation `crewai-sdlc-run` for the workflow ID | exactly one, queryable within ~30s |
| CrewAI instrumentation | `ProviderFreeFlow.kickoff` observation under the smoke trace | present (manual check; the smoke command does not assert it) |
| Failure logging | `Langfuse flush failed: <ExceptionType>` | absent |

## Limitations

- Live evidence covers a provider-free CrewAI Flow. Agent, task, LLM, and tool observations from an LLM-backed run have not been verified live.
- The smoke trace confirmation relies on the Langfuse v4 observations API; a different Langfuse version or deployment mode may need a different confirmation call.
- The live smoke run preceded a docstring-only edit to `smoke_tracing.py`. The unit tests and lint were re-run afterwards, and no further live run was made so only one Flow trace exists.
- Local environment only. There are no dashboards or alerts.

## Stop conditions

Stop the release and roll back if any of these occur:

- The health endpoint does not return HTTP 200.
- `auth_check()` is rejected.
- The flush fails or the trace is not visible after the polling window.
- More than one `crewai-sdlc-run` trace appears for a single smoke workflow.
- The smoke trace has no `ProviderFreeFlow.kickoff` observation, which means CrewAI is not instrumented.
- A key value, credential, or kickoff payload appears in command output, logs, or trace metadata.
- The test suite or lint fails.
- Workflow behavior changes (approval gates, retries, kickoff results or exceptions) because of tracing.

## Rollback

Nothing outside Langfuse tracing needs to change, and no data migration is involved.

1. Stop the Langfuse stack only; do not remove volumes:
   ```powershell
   Set-Location D:\dev\langfuse
   docker compose stop
   ```
   Tracing then fails quietly: a flush error is logged by exception type and does not alter the workflow.
2. To remove only the Langfuse changes, revert the tracing commits (`645a367`, `fd33c89`, `d710b74`, `9108d66`) and the later Langfuse fix-wave commit, plus these two documents, and delete the `LANGFUSE_*` entries from `crewai_sdlc_poc\.env`.
3. To invalidate the local keys, delete or rotate the API key pair in the Langfuse UI under Project Settings → API Keys. Then remove or replace the matching `LANGFUSE_PUBLIC_KEY` and `LANGFUSE_SECRET_KEY` entries in `D:\dev\crewai-demo\.env` and `crewai_sdlc_poc\.env`, and remove or replace the matching `LANGFUSE_INIT_PROJECT_PUBLIC_KEY` and `LANGFUSE_INIT_PROJECT_SECRET_KEY` entries in `D:\dev\langfuse\.env`.
4. Re-run `python -m pytest -q --basetemp=.pytest-tmp` from `crewai_sdlc_poc` to confirm the remaining workflow tests pass.
