import json

from crewai_sdlc_poc.reporting import (
    execute_command,
    generate_workflow_coverage,
    write_execution_report,
)


def test_execute_command_records_real_process_evidence():
    evidence = execute_command(["python", "-c", "print('reported')"])

    assert evidence["exit_code"] == 0
    assert evidence["stdout"] == "reported\n"
    assert evidence["stderr"] == ""
    assert evidence["duration_seconds"] >= 0
    assert evidence["timestamp"]


def test_execution_report_is_persistent_and_json(tmp_path):
    evidence = execute_command(["python", "-c", "print('ok')"])
    report = write_execution_report(
        tmp_path / "execution-report.json",
        {"workflow_id": "wf-1", "commands": [evidence]},
    )

    assert report.exists()
    assert json.loads(report.read_text(encoding="utf-8"))["workflow_id"] == "wf-1"


def test_workflow_coverage_covers_mock_and_real_modes():
    coverage = generate_workflow_coverage()

    assert coverage["workflow"] == "AI-native SDLC"
    assert "mocked" in coverage
    assert "real_crewai" in coverage
