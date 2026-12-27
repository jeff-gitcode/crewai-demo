import json

from crewai_sdlc_poc.reporting import (
    append_command_evidence,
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


def test_append_command_evidence_preserves_history(tmp_path):
    evidence_path = tmp_path / "cli-command-evidence.json"
    append_command_evidence(evidence_path, {"argv": ["python", "status"], "exit_code": 0})
    append_command_evidence(evidence_path, {"argv": ["python", "resume"], "exit_code": 1})

    evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
    assert [command["exit_code"] for command in evidence["commands"]] == [0, 1]


def test_append_command_evidence_rejects_corrupt_json(tmp_path):
    evidence_path = tmp_path / "cli-command-evidence.json"
    evidence_path.write_text("{corrupt", encoding="utf-8")

    try:
        append_command_evidence(evidence_path, {"exit_code": 0})
    except RuntimeError as exc:
        assert "corrupt CLI evidence JSON" in str(exc)
    else:
        raise AssertionError("corrupt CLI evidence JSON must fail loudly")

    assert evidence_path.read_text(encoding="utf-8") == "{corrupt"
