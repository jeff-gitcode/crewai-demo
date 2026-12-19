# Execution Report

## Purpose

This report documents Task 8 acceptance evidence for execution reports and CLI
approval commands. Machine-readable evidence is stored in
`crewai_sdlc_poc/reports/test-report.json` and
`crewai_sdlc_poc/reports/cli-command-evidence.json`.

## Real command evidence

The test-report CLI runs the following real local processes:

1. `python -m pytest -v`
2. `python -m ruff check crewai_sdlc_poc/src crewai_sdlc_poc/tests`
3. `python -m compileall -q crewai_sdlc_poc/src crewai_sdlc_poc/tests`

Each command record contains exit code, stdout, stderr, duration, and UTC timestamp.

## Mocked versus real CrewAI execution

- **Mocked:** Crew/flow unit tests use fake stage runners and command runners. Mocked
  pass/fail results prove POC control flow only.
- **Real CrewAI:** No real LLM kickoff is claimed unless executed outside the mocked
  suite with provider credentials and a recorded successful command. This Task 8
  test-report command does not use real CrewAI.

## CLI acceptance

- `status` loads persisted workflow state.
- `approve` records APPROVE for architecture or final.
- `reject` records REJECT and persists the failed workflow state.
- `resume` invokes the workflow with persisted state.
- `approve-architecture`, `approve-final`, `reject-architecture`, and `reject-final`
  are explicit convenience commands.
- `test-report` runs and records pytest, Ruff, and compile evidence.
