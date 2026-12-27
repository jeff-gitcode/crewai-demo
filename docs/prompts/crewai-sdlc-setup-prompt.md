# CrewAI SDLC Install and Setup Prompt

Use this prompt with an AI coding agent to install and verify the reusable CrewAI SDLC
core. It is grounded in [the user guide](../crewai-sdlc-user-guide.md) and the package
[README](../../packages/crewai_sdlc/README.md).

- **Source branch (until merged):** `feature/crewai-sdlc-reusable-core` (verified commit `0050f8c`)
- **Package path:** `packages/crewai_sdlc/`
- **Console command:** `crewai-sdlc` (module fallback: `python -m crewai_sdlc_poc.cli`)

## Prompt (copy everything in this block)

```text
You are setting up the reusable CrewAI SDLC in this repository.

Read these files first:
- docs/crewai-sdlc-user-guide.md
- packages/crewai_sdlc/README.md
- packages/crewai_sdlc/.env.example

Scope and guardrails:
- Install and verify the package only. Do not modify POC source code.
- Do not commit, push, create a PR, or start a live LLM workflow without my explicit approval.
- Never print, echo, log, or commit credential values.
- Keep all generated artifacts local and gitignored.

Steps:
1. Check the repository and branch. If you are in the crewai-demo repository and
   packages/crewai_sdlc is missing, fetch/check out feature/crewai-sdlc-reusable-core
   (commit 0050f8c) or confirm the local packages/crewai_sdlc path exists.
2. Install the package into a local virtual environment:
     cd packages/crewai_sdlc
     python -m pip install -e ".[dev]"
   Then verify the CLI entry points:
     crewai-sdlc --help
     python -m crewai_sdlc_poc.cli --help
3. Run deterministic verification and report exact pass/fail counts:
     uv run --extra dev pytest -q
     uv run --extra dev ruff check src tests
   Do not run live_crewai tests or E2E journeys unless I ask.
4. Confirm local-only artifacts are ignored (.env, .venv/, .pytest-tmp/, .sdlc-runs/)
   and do not add any secret files or values.
5. Configure the model only if I provide credentials:
   - Copy .env.example to .env.
   - Set MODEL and OPENCODE_API_KEY (or explain the change needed for another provider).
   - Export with: set -a; . ./.env; set +a
   If I do not provide credentials, stop after deterministic verification and state exactly
   what is needed for a live LLM run.
6. Optional Docker validation sandbox:
   - If Docker is available, build:
       docker build -f Dockerfile.validation -t crewai-sdlc-validation:local .
   - If Docker is unavailable, report that host sandbox mode requires
     ALLOW_HOST_SANDBOX_TESTS=true and ask before enabling it.
7. Finish with a short report containing:
   - installed command and package path
   - exact test and lint results
   - files changed
   - whether .sdlc.toml/profile configuration or credentials are still needed
   - the next command to start a workflow, without running it

Acceptance criteria:
- `crewai-sdlc --help` or `python -m crewai_sdlc_poc.cli --help` exits 0.
- The unit/flow suite passes, or failures are reported with exact output.
- Ruff passes, or failures are reported with exact output.
- No credentials, secrets, .env files, or generated run artifacts are staged.
- No commits, pushes, PRs, or live LLM runs were performed.
```

## Optional follow-up prompt: first workflow

Use this only after the setup prompt succeeds and you have accepted the verification report.
Replace the objective with your own domain and requirements.

```text
Run the first general-purpose CrewAI SDLC workflow in this repository.

1. Confirm the package is installed and MODEL/OPENCODE_API_KEY (or the configured provider)
   are available in the environment. Do not print credential values.
2. Create .sdlc.toml in the project root with `profile = "fastapi"` unless I ask for another
   registered profile.
3. Start the workflow and stop at the first human gate:
     crewai-sdlc start \
       --objective "Build a FastAPI inventory API with /items CRUD, 404 for unknown ids, 422 for invalid payloads, and an OpenAPI readiness probe" \
       --state-root .sdlc-runs
4. Report the workflow_id, stage, status, and artifact paths from the JSON report.
5. Show me requirements.md and design.md from .sdlc-runs/<workflow-id>/ and wait for my
   architecture approval or rejection feedback. Do not approve a gate on my behalf.
```

## Notes and caveats

- **Branch not merged yet:** use `feature/crewai-sdlc-reusable-core` (commit `0050f8c`) until
  the package is merged; switch the prompt to `master` only after the merge.
- **No repo-patch mode yet:** generated files land under `.sdlc-runs/<workflow-id>/app/`
  (or the profile's `app_directory`), not directly into an existing project source tree.
- **Profiles:** only `fastapi` is built in; custom profiles are registered in-process today.
- **Credentials:** never put real credentials in the prompt; let the agent read local env or
  ask for them.
- **Verification is mandatory:** `--help` alone does not prove setup; require the unit suite
  and Ruff results.

## Related docs

- [CrewAI SDLC User Guide](../crewai-sdlc-user-guide.md)
- [Reusable package README](../../packages/crewai_sdlc/README.md)
- [Architecture and detailed design](../architecture.md)
