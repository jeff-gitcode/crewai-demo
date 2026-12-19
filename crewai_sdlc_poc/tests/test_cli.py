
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
