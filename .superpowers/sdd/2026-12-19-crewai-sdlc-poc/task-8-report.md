# Task 8 Report

## Summary

Task 8 adds CLI execution reporting, approval/rejection commands, test-report
generation, README instructions, and acceptance evidence.

## Implemented

- Added `crewai_sdlc_poc/src/crewai_sdlc_poc/reporting.py`.
- Added `status`, `approve`, `reject`, `resume`, `test-report`,
  `approve-architecture`, `approve-final`, `reject-architecture`, and
  `reject-final` CLI commands.
- Added JSON reports under `crewai_sdlc_poc/reports/`.
- Added setup, run, approval, generated API, and test-report documentation.
- Added focused reporting and CLI tests.

## Command Evidence

The machine-readable pytest/Ruff/compile report is:
`crewai_sdlc_poc/reports/test-report.json`.

Evidence recorded at `2026-12-19T09:27:22.037755+00:00`:

| Check | Exit code | Duration |
|---|---:|---:|
| `python -m pytest -v --basetemp=.pytest-tmp` | 0 | 52.070583 s |
| `python -m ruff check crewai_sdlc_poc/src crewai_sdlc_poc/tests` | 0 | 0.382144 s |
| `python -m compileall -q crewai_sdlc_poc/src crewai_sdlc_poc/tests` | 0 | 0.328741 s |

Each command record also contains stdout, stderr, timestamp, and duration.

## Acceptance Evidence

- CLI help includes all required commands.
- Targeted reporting/CLI tests: 6 passed.
- Full suite: 173 passed.
- Ruff: passed.
- Python compileall: passed.
- Approval and rejection states persist through the existing atomic workflow storage.
- Test-report JSON and human execution documentation are present.

## Mocked vs Real CrewAI

- Mocked execution is real and covered by deterministic pytest tests using fake
  stage runners and command runners. It proves POC control flow and persistence.
- No real CrewAI LLM kickoff was executed for this report.
- Real CrewAI execution is documented separately and is not represented by mocked
  pass/fail results.

## Round 1 Fix Report

### Findings fixed

1. CLI evidence writes are opt-in for in-process calls. Real `__main__` execution
   passes `write_evidence=True`, while unit tests call `main()` without that flag.
2. CLI evidence now appends to `cli-command-evidence.json`, preserves existing
   command history, and records `sys.executable`, the real executable/argv, exit code,
   stdout, stderr, duration, and timestamp.
3. The generated API README command uses
   `crewai_sdlc_poc.generated_todo_app.main:app`.
4. README state storage is corrected to
   `.sdlc-runs/<workflow-id>/workflow.json`.
5. `approve --action` and `reject --kind` are now required argparse choices.
6. README explicitly states that `start --objective` runs requirements and no
   separate requirements subcommand exists.

### Round 1 test names

- `test_explicit_approval_choices_are_required`
- `test_in_process_main_does_not_rewrite_cli_evidence`
- `test_real_subprocess_appends_cli_evidence`
- `test_append_command_evidence_preserves_history`
- Existing CLI/reporting tests:
  `test_help_lists_required_commands`,
  `test_status_and_explicit_approval_commands`,
  `test_reject_command_persists_rejected_state`,
  `test_execute_command_records_real_process_evidence`,
  `test_execution_report_is_persistent_and_json`,
  `test_workflow_coverage_covers_mock_and_real_modes`.

### Exact commands and output

```text
python -m pytest crewai_sdlc_poc/tests/test_cli.py crewai_sdlc_poc/tests/test_reporting.py -q --basetemp=.pytest-tmp
10 passed in 19.94s
```

```text
python -m ruff check crewai_sdlc_poc/src crewai_sdlc_poc/tests
All checks passed!
```

```text
python -m compileall -q crewai_sdlc_poc/src crewai_sdlc_poc/tests
exit code 0
```

```text
python -m crewai_sdlc_poc.cli test-report --reports-dir crewai_sdlc_poc/reports
exit code 0
pytest: 177 passed, 123 warnings in 69.47s
Ruff: exit code 0
compileall: exit code 0
```

The generated report is
`crewai_sdlc_poc/reports/test-report.json`; appended real CLI history is
`crewai_sdlc_poc/reports/cli-command-evidence.json`.

### Round 1 concerns

- No real CrewAI/LLM kickoff was executed; the 177 passing tests are mocked/unit
  execution and do not establish real provider behavior.
- Tracked CLI evidence already contains older history records created before the
  round-1 executable/argv fields were implemented; append logic preserves them,
  and new subprocess records include the complete fields.

## Round 2 Fix Report

### Findings fixed

1. `append_command_evidence` now raises `RuntimeError` for corrupt JSON or invalid
   evidence structure. It never replaces or truncates the bad file.
2. `test-report` is explicitly excluded from CLI evidence appends. The tracked
   `cli-command-evidence.json` was reset to an empty command history, and README
   documents the separation.
3. Real subprocess evidence uses `sys.orig_argv` (with an equivalent fallback).
   The subprocess test asserts the full invocation includes the executable,
   `-m`, module name, command, and options.
4. Legacy test-generated records were removed from tracked CLI evidence.

### Round 2 test names

- `test_append_command_evidence_rejects_corrupt_json`
- `test_real_subprocess_appends_cli_evidence`
- `test_real_subprocess_test_report_does_not_append_cli_evidence`
- Existing `test_append_command_evidence_preserves_history`

### Exact commands and output

```text
python -m pytest crewai_sdlc_poc/tests/test_cli.py crewai_sdlc_poc/tests/test_reporting.py -q --basetemp=.pytest-tmp
............                                                                 [100%]
12 passed in 29.45s
```

```text
python -m pytest -q --basetemp=.pytest-tmp
179 passed, 123 warnings in 83.63s
```

```text
python -m ruff check crewai_sdlc_poc/src crewai_sdlc_poc/tests
All checks passed!
```

```text
python -m compileall -q crewai_sdlc_poc/src crewai_sdlc_poc/tests
exit code 0
```

```text
python -m crewai_sdlc_poc.cli test-report --reports-dir crewai_sdlc_poc/reports --pytest-arg crewai_sdlc_poc/tests/test_reporting.py
exit code 0
pytest reporting subset: 5 passed
Ruff: exit code 0
compileall: exit code 0
```

The machine-readable test report was regenerated at
`crewai_sdlc_poc/reports/test-report.json`. The CLI evidence file is
`crewai_sdlc_poc/reports/cli-command-evidence.json` with no legacy records.

### Round 2 concerns

- Real CrewAI/LLM execution remains out of scope and unexecuted.
- The test-report subprocess is intentionally not added to CLI evidence.
