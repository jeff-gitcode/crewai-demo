# E2E Testing Design for the CrewAI SDLC POC

Date: 2026-12-20
Status: Approved

## Goal

Add an end-to-end test layer that proves the POC's CLI-driven workflow across process
boundaries: real argument parsing, real persisted state, real validation commands, real
approval decisions, and real evidence files. Only the LLM agents are faked.

The existing 199-test suite already covers orchestration with in-process fakes; this design
deliberately targets the gaps: subprocess CLI invocation, state persistence across
processes, host-validated generated code, and an automated API smoke check.

## Non-goals

- No real provider credential or CrewAI kickoff. That remains the opt-in `live_crewai` tier.
- No Docker-isolation journey in the first iteration; the default E2E path uses host
  validators with trusted fixture-generated code. Docker remains covered by
  `tests/test_validation_image.py` and the closeout verification.
- No new test-only switches in production code.

## Chosen approach: test-side CLI driver

A test-side module constructs a scripted `FakeRunner` and calls
`cli.main(argv, runner_factory=..., write_evidence=True)` inside a subprocess. pytest
drives that module with `sys.executable -m tests.e2e._cli_entry`. This exercises the real
CLI parsing, state persistence, command execution, and evidence writing without adding a
fake-runner switch to `crewai_sdlc_poc.cli`.

Alternatives considered:

1. **Production env-gated fake runner** — tests the shipped `python -m crewai_sdlc_poc.cli`
   entry point but permanently adds test-only production surface with accidental-enable
   risk. Rejected.
2. **In-process `main()` with injected runner** — faster but misses the process boundary,
   which is the point of this layer. Rejected.

## Architecture and layout

- `tests/e2e/__init__.py` — makes the driver importable as a module.
- `tests/e2e/fakes.py` — deterministic `FakeRunner` with scripted stage outputs and a JSON
  side-channel call log (stage name plus the inputs each stage received).
- `tests/e2e/_cli_entry.py` — subprocess entry: builds the fake runner, calls `cli.main`
  with `write_evidence=True`, and exits with the CLI return code.
- `tests/e2e/conftest.py` — fixtures for an isolated `state_root`, `reports_dir`, the call
  log path, `run_cli()` subprocess helper, and the API-server helper.
- `tests/e2e/test_workflow_e2e.py` — the three journeys, marked `@pytest.mark.e2e`.

Each subprocess environment sets:

- `PYTHONPATH` including `crewai_sdlc_poc/src`, so imports work from the worktree root.
- `CREWAI_TRACING_ENABLED=false`.
- `ALLOW_HOST_SANDBOX_TESTS=true` and a PATH narrowed to the Python executable directory,
  so `docker` is not found and the host validation path is selected.
- No provider credentials; secret scrubbing still applies to the host subprocess.

Every CLI invocation passes `--state-root <tmp_path>/.sdlc-runs` and
`--reports-dir <tmp_path>/reports`, so committed evidence files are never overwritten.
The fake runner writes its call log to `<state_root>/e2e-calls.json` for assertions that
need to inspect inputs passed inside the subprocess.

## Journeys

1. **Happy path** — `start --objective` → architecture pause → `approve --kind
   architecture --action APPROVE` → `resume` → final pause → `approve --kind final --action
   APPROVE` → `resume` → `COMPLETED`.
2. **Rejection and revision** — `start` → `reject --kind architecture --feedback "Add PUT
   and DELETE to the design"` → `resume` → architecture is re-run with the feedback in the
   design input, then approved and resumed to completion.
3. **Interrupt and resume** — `start` → `status` (assert persisted stage/status) → approve
   architecture in a separate process → `resume` in a third process → `COMPLETED`. Each
   step is a fresh subprocess, proving persistence across process boundaries.

## Assertions

- Every subprocess returns 0 and its stdout is parseable CLI JSON with the expected
  `workflow_id`, `stage`, `status`, approval decisions, and evidence fields.
- The persisted `workflow.json` matches the reported state; `objective.md`,
  `requirements.md`, `design.md`, generated sources, and generated tests exist.
- Final state has `test_results.passed`, `test_results.readiness_passed`, and a clean
  `review_result`.
- The fake-runner call log proves the rejection feedback reached the second design call.
- `cli-command-evidence.json` in the temp reports dir records real approve/reject/resume
  invocations; `test-report.json` is not touched.
- Happy path boots `uvicorn` on an ephemeral local port, polls `/openapi.json`, and checks
  the same ten CRUD/status cases as the manual smoke script via `httpx`, then terminates
  the server in `finally`.
- No provider credential name or value appears in state, reports, or generated files.

## Gating, error handling, runtime

- Register the `e2e` marker in both the root `pytest.ini` and
  `crewai_sdlc_poc/pyproject.toml`; add `-m "not e2e"` to their default addopts so a plain
  `pytest -q` stays fast. Run the layer explicitly with `pytest -m e2e`.
- Use bounded timeouts: 120 s per CLI subprocess, 30 s for API readiness. On failure,
  surface captured stdout/stderr in the assertion message.
- Cleanup is fixture-driven (`tmp_path`) plus an explicit `finally` for the API server;
  no orphaned processes or writes to the repository's committed reports.
- Expected runtime: roughly 15–30 s for all three journeys.

## Risks and mitigations

- **Host execution of generated code** — safe here because stage outputs come from the
  deterministic fake runner, not an LLM; validation still runs real commands with secret
  env vars scrubbed.
- **PATH narrowing on Windows** — keep the Python executable directory and system
  directory in PATH; verify `docker` resolves to nothing before each journey.
- **CLI reports directory default** — always pass `--reports-dir`; otherwise E2E would
  overwrite the repository evidence.

## Follow-on

After this design is implemented, the optional live-CrewAI tier can reuse the same journey
scripts by swapping the fake runner for `CrewStageRunner` behind the `live_crewai` marker.
