# CrewAI SDLC Core

A reusable, Flow-first SDLC orchestration package extracted from the CrewAI AI-Native SDLC
POC. It drives five CrewAI roles through requirements, architecture, implementation, QA,
validation/repair, review, and two human approval gates with deterministic state,
persistence, evidence, and optional Langfuse tracing.

The import package name remains `crewai_sdlc_poc` for backward compatibility. The
distribution name is `crewai-sdlc-poc` and the CLI entry point is `crewai-sdlc`.

Full usage instructions, CLI reference, profile contract, sandbox rules, and troubleshooting
are in the [CrewAI SDLC User Guide](../../docs/crewai-sdlc-user-guide.md).

## Install

From this repository:

```sh
pip install -e "packages/crewai_sdlc[dev]"
```

Or with uv:

```sh
uv tool install ./packages/crewai_sdlc
```

## Run

```sh
crewai-sdlc --help
# or
python -m crewai_sdlc_poc.cli --help
```

Typical objective workflow:

```sh
crewai-sdlc start --objective "Build a FastAPI inventory API with /items CRUD"
crewai-sdlc status --workflow-id <id>
crewai-sdlc approve --workflow-id <id> --kind architecture --action APPROVE
crewai-sdlc resume --workflow-id <id>
crewai-sdlc approve --workflow-id <id> --kind final --action APPROVE
crewai-sdlc resume --workflow-id <id>
```

State and generated artifacts live under `.sdlc-runs/<workflow-id>/` by default and can be
relocated with `--state-root`. Every CLI command reloads state from disk, so workflows are
resumable across processes. Rejections preserve feedback and requeue the gate for revision;
an approval gate can never be bypassed.

## Credentials

Copy `.env.example` to `.env`, set `MODEL` and the matching provider key (for the built-in
OpenCode Console Go factory, `OPENCODE_API_KEY`), then export the values into the shell:

```sh
set -a; . ./.env; set +a
```

Never commit `.env` or real credentials. The deterministic test suite and fake-runner
journeys need no provider credentials.

## Project profiles

The generic Flow, state machine, gates, retry/review policies, persistence, evidence, and
tracing are shared. Stack-specific behavior belongs to a **project profile**. The built-in
`fastapi` profile supplies:

- task prompts and output models for a generated FastAPI service
- design validation rules (`validate_design`)
- validation command checks (`compileall`, `ruff`, `pytest`, readiness probe)
- the fixed readiness probe (`test_readiness.py`)
- the command allowlist
- the generated artifact directory name (`app`)

### Selecting a profile

Resolution order:

1. explicit `--profile <name>` on workflow CLI commands
2. `SDLC_PROFILE` environment variable
3. `profile = "<name>"` in `.sdlc.toml` in the current project root
4. default: `fastapi`

Example `.sdlc.toml`:

```toml
profile = "fastapi"
```

Current built-in profiles: `fastapi`.

### Defining a custom profile

Subclass `FastAPIProfile` (or implement the `ProjectProfile` protocol) and register it:

```python
from pathlib import Path

from crewai_sdlc_poc.profiles import FastAPIProfile, register_profile


class MyServiceProfile(FastAPIProfile):
    name = "my-service"
    app_directory = "service"

    def validation_checks(self):
        return (
            ("syntax", ["python", "-m", "compileall", "-q", "."], 120.0),
            ("tests", ["python", "-m", "pytest", "-q"], 300.0),
        )

    def allowed_commands(self):
        return ("python", "pytest")

    def write_readiness_probe(self, app_directory: Path) -> Path | None:
        return None


register_profile(MyServiceProfile())
```

Then run with `--profile my-service`, `SDLC_PROFILE=my-service`, or `.sdlc.toml`.
Custom profiles are registered in-process: add them under
`src/crewai_sdlc_poc/profiles/` and register in `profiles/__init__.py`, or call
`crewai_sdlc_poc.cli.main([...])` from a wrapper that registers the profile. Loading profile
modules via `--profile-module` or entry points is a future extension.

### Profile contract

```python
class ProjectProfile(Protocol):
    name: str
    app_directory: str

    def build_tasks(self, agents) -> StageTasks: ...
    def validate_design(self, output) -> list[str]: ...
    def validation_checks(self) -> tuple[CheckSpec, ...]: ...
    def allowed_commands(self) -> tuple[str, ...]: ...
    def write_readiness_probe(self, app_directory: Path) -> Path | None: ...
```

A `CheckSpec` is `(name, argv, timeout_seconds)`. Checks run in the profile's
`app_directory` through the injected command runner (default: allowlisted Docker-first
sandbox). Exit codes `125/126/127` are tool failures and bypass repair; other failures are
repaired up to three attempts.

## Test

```sh
uv run --extra dev pytest -q
uv run --extra dev pytest -m e2e -v
uv run --extra dev ruff check src tests
```

The default suite covers state, flow, policies, tools/sandbox, tracing, reporting, the
FastAPI profile, and the deterministic Todo fallback app. The E2E layer drives the real CLI
across subprocesses with deterministic fake agents and real validation commands.

## Repository layout

| Path | Purpose |
|---|---|
| `src/crewai_sdlc_poc/flows/sdlc_flow.py` | Flow orchestration, gates, validation loop, state guards |
| `src/crewai_sdlc_poc/crews/sdlc_crews.py` | `StageRunner` protocol and `CrewStageRunner` |
| `src/crewai_sdlc_poc/profiles/` | `ProjectProfile` contract, registry, built-in `FastAPIProfile` |
| `src/crewai_sdlc_poc/tasks.py` | Stage output models, `StageTasks`/`StageCrews`, default task wrapper |
| `src/crewai_sdlc_poc/state.py`, `storage.py` | Typed workflow state and atomic JSON persistence |
| `src/crewai_sdlc_poc/tools/` | Workspace file tools, command allowlist, sandbox, approvals |
| `src/crewai_sdlc_poc/policies/` | Retry budget and review severity policies |
| `src/crewai_sdlc_poc/tracing.py`, `smoke_tracing.py` | Langfuse config, instrumentation, smoke check |
| `src/crewai_sdlc_poc/generated_todo_app/` | Deterministic fallback Todo API |
| `tests/` | Unit/flow, E2E, profile, tool, tracing tests |
| `Dockerfile.validation` | Python 3.13 validation image |
