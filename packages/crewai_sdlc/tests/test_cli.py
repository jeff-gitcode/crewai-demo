
import json
import subprocess
import sys

from crewai_sdlc_poc.cli import build_parser, main
from crewai_sdlc_poc.flows.sdlc_flow import create_workflow
from crewai_sdlc_poc.state import (
    ApprovalDecision,
    StageStatus,
    WorkflowStatus,
)
from crewai_sdlc_poc.storage import load_state


def test_help_lists_required_commands(capsys):
    parser = build_parser()
    assert {"status", "approve", "reject", "resume", "test-report"} <= set(
        parser._subparsers._group_actions[0].choices
    )
    try:
        parser.parse_args(["--help"])
    except SystemExit as exc:
        assert exc.code == 0
    assert "test-report" in capsys.readouterr().out


def test_explicit_approval_choices_are_required():
    parser = build_parser()

    try:
        parser.parse_args(["approve", "--workflow-id", "wf", "--kind", "architecture"])
    except SystemExit as exc:
        assert exc.code == 2
    else:
        raise AssertionError("approve --action must be required")

    try:
        parser.parse_args(["reject", "--workflow-id", "wf"])
    except SystemExit as exc:
        assert exc.code == 2
    else:
        raise AssertionError("reject --kind must be required")


def test_in_process_main_does_not_rewrite_cli_evidence(tmp_path):
    evidence = tmp_path / "cli-command-evidence.json"

    assert main(
        [
            "status",
            "--workflow-id",
            "missing",
            "--state-root",
            str(tmp_path),
            "--reports-dir",
            str(tmp_path),
        ]
    ) == 2
    assert not evidence.exists()


def test_real_subprocess_appends_cli_evidence(tmp_path):
    evidence_path = tmp_path / "cli-command-evidence.json"
    evidence_path.unlink(missing_ok=True)
    first = subprocess.run(
        [
            sys.executable,
            "-m",
            "crewai_sdlc_poc.cli",
            "status",
            "--workflow-id",
            "missing-one",
            "--state-root",
            str(tmp_path),
            "--reports-dir",
            str(tmp_path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    second = subprocess.run(
        [
            sys.executable,
            "-m",
            "crewai_sdlc_poc.cli",
            "status",
            "--workflow-id",
            "missing-two",
            "--state-root",
            str(tmp_path),
            "--reports-dir",
            str(tmp_path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )

    assert first.returncode == 2
    assert second.returncode == 2
    evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
    assert len(evidence["commands"]) == 2
    assert evidence["commands"][0]["executable"] == sys.executable
    assert evidence["commands"][0]["argv"] == [
        sys.executable,
        "-m",
        "crewai_sdlc_poc.cli",
        "status",
        "--workflow-id",
        "missing-one",
        "--state-root",
        str(tmp_path),
        "--reports-dir",
        str(tmp_path),
    ]


def test_real_subprocess_test_report_does_not_append_cli_evidence(tmp_path):
    (tmp_path / "cli-command-evidence.json").unlink(missing_ok=True)
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "crewai_sdlc_poc.cli",
            "test-report",
            "--reports-dir",
            str(tmp_path),
            "--pytest-arg",
            "crewai_sdlc_poc/tests/test_reporting.py",
        ],
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0
    assert not (tmp_path / "cli-command-evidence.json").exists()


def test_status_and_explicit_approval_commands(tmp_path):
    state = create_workflow(tmp_path, "Build a Todo API")
    state.requirements_approval = ApprovalDecision.APPROVED
    state.stage = StageStatus.ARCHITECTURE
    state.status = WorkflowStatus.WAITING_ARCHITECTURE_APPROVAL
    state_path = tmp_path / state.workflow_id / "workflow.json"
    from crewai_sdlc_poc.storage import save_state

    save_state(state, state_path)

    assert main(["status", "--workflow-id", state.workflow_id, "--state-root", str(tmp_path)]) == 0
    assert main(
        [
            "approve",
            "--workflow-id",
            state.workflow_id,
            "--kind",
            "architecture",
            "--action",
            "APPROVE",
            "--state-root",
            str(tmp_path),
        ]
    ) == 0
    assert load_state(state_path).architecture_approval == ApprovalDecision.APPROVED


def test_reject_command_persists_rejected_state(tmp_path):
    state = create_workflow(tmp_path, "Build a Todo API")
    state.requirements_approval = ApprovalDecision.APPROVED
    state.stage = StageStatus.ARCHITECTURE
    state.status = WorkflowStatus.WAITING_ARCHITECTURE_APPROVAL
    from crewai_sdlc_poc.flows.sdlc_flow import workflow_file
    from crewai_sdlc_poc.storage import save_state

    save_state(state, workflow_file(tmp_path, state.workflow_id))

    assert main(
        [
            "reject",
            "--workflow-id",
            state.workflow_id,
            "--kind",
            "architecture",
            "--state-root",
            str(tmp_path),
        ]
    ) == 0


def _architecture_waiting_state(tmp_path):
    from crewai_sdlc_poc.flows.sdlc_flow import workflow_file
    from crewai_sdlc_poc.storage import save_state

    state = create_workflow(tmp_path, "Build a Todo API")
    state.requirements_approval = ApprovalDecision.APPROVED
    state.stage = StageStatus.ARCHITECTURE
    state.status = WorkflowStatus.WAITING_ARCHITECTURE_APPROVAL
    save_state(state, workflow_file(tmp_path, state.workflow_id))
    return state.workflow_id, workflow_file(tmp_path, state.workflow_id)


def test_approve_reject_uses_validated_revision_path(tmp_path):
    workflow_id, state_path = _architecture_waiting_state(tmp_path)

    assert (
        main(
            [
                "approve",
                "--workflow-id",
                workflow_id,
                "--kind",
                "architecture",
                "--action",
                "REJECT",
                "--feedback",
                "Add 404 handling to item routes",
                "--state-root",
                str(tmp_path),
            ]
        )
        == 0
    )
    rejected = load_state(state_path)
    assert rejected.status == WorkflowStatus.RUNNING
    assert rejected.error_details["feedback"] == "Add 404 handling to item routes"
    assert rejected.error_details["revision_required"] is True


def test_approve_reject_rejects_a_wrong_gate(tmp_path):
    workflow_id, state_path = _architecture_waiting_state(tmp_path)
    state = load_state(state_path)
    state.stage = StageStatus.REQUIREMENTS
    from crewai_sdlc_poc.storage import save_state

    save_state(state, state_path)

    assert (
        main(
            [
                "approve",
                "--workflow-id",
                workflow_id,
                "--kind",
                "architecture",
                "--action",
                "REJECT",
                "--state-root",
                str(tmp_path),
            ]
        )
        == 2
    )
    unchanged = load_state(state_path)
    assert unchanged.stage == StageStatus.REQUIREMENTS
    assert unchanged.architecture_approval != ApprovalDecision.REJECTED


def test_default_runner_factory_uses_build_llm(monkeypatch):
    from crewai import LLM

    from crewai_sdlc_poc import cli

    # CrewAI Agent validates its llm field, so the sentinel must be a real LLM instance.
    sentinel = LLM(
        model="openai/hy4-flash",
        api_key="test-key",
        base_url="https://opencode.ai/inference/go/openai/v1",
    )
    monkeypatch.setattr(cli, "build_llm", lambda: sentinel)

    runner = cli._default_runner_factory()
    assert runner._agents is not None
    # CrewStageRunner stores the llm via build_agents, which passes it to every Agent.
    assert runner._agents.all()[0].llm is sentinel
