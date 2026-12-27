from crewai_sdlc_poc.cli import apply_architecture_rejection
from crewai_sdlc_poc.state import ApprovalDecision, StageStatus, WorkflowState, WorkflowStatus


def test_architecture_rejection_requeues_architecture_revision(tmp_path):
    state = WorkflowState(
        workflow_id="arch-revision",
        stage=StageStatus.ARCHITECTURE,
        status=WorkflowStatus.WAITING_ARCHITECTURE_APPROVAL,
    )
    updated = apply_architecture_rejection(
        state,
        feedback="Add a service boundary and update the API contract.",
    )

    assert updated.architecture_approval == ApprovalDecision.REJECTED
    assert updated.stage == StageStatus.ARCHITECTURE
    assert updated.status == WorkflowStatus.RUNNING
    assert updated.error_details["feedback"].startswith("Add a service boundary")


def test_final_rejection_requeues_review_revision(tmp_path):
    state = WorkflowState(
        workflow_id="final-revision",
        stage=StageStatus.REVIEW,
        status=WorkflowStatus.WAITING_FINAL_APPROVAL,
    )
    updated = apply_architecture_rejection(
        state,
        feedback="Fix the missing 404 test.",
        final=True,
    )

    assert updated.final_approval == ApprovalDecision.REJECTED
    assert updated.stage == StageStatus.REVIEW
    assert updated.status == WorkflowStatus.RUNNING
    assert updated.error_details["feedback"].startswith("Fix the missing")


def test_architecture_rejection_rejects_wrong_stage():
    state = WorkflowState(
        workflow_id="wrong-architecture-stage",
        stage=StageStatus.REVIEW,
        status=WorkflowStatus.WAITING_FINAL_APPROVAL,
    )

    try:
        apply_architecture_rejection(state, feedback="Wrong gate")
    except ValueError as exc:
        assert "architecture" in str(exc)
    else:
        raise AssertionError("architecture rejection must validate stage")


def test_final_rejection_rejects_wrong_stage():
    state = WorkflowState(
        workflow_id="wrong-final-stage",
        stage=StageStatus.ARCHITECTURE,
        status=WorkflowStatus.WAITING_ARCHITECTURE_APPROVAL,
    )

    try:
        apply_architecture_rejection(
            state,
            feedback="Wrong gate",
            final=True,
        )
    except ValueError as exc:
        assert "final" in str(exc)
    else:
        raise AssertionError("final rejection must validate stage")
