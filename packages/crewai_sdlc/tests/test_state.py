import json

import pytest

from crewai_sdlc_poc.state import (
    ApprovalDecision,
    StageStatus,
    WorkflowState,
    WorkflowStatus,
)
from crewai_sdlc_poc.storage import find_resumable_state, load_state, save_state


def test_initial_state_uses_explicit_defaults():
    state = WorkflowState(workflow_id="workflow-001")

    assert state.stage == StageStatus.REQUIREMENTS
    assert state.status == WorkflowStatus.PENDING
    assert state.architecture_approval == ApprovalDecision.PENDING
    assert state.final_approval == ApprovalDecision.PENDING
    assert state.implementation_status == "pending"
    assert state.test_results == {}
    assert state.retry_count == 0
    assert state.review_result == {}
    assert state.error_details is None
    assert state.artifact_paths == {}


def test_explicit_status_and_stage_transitions():
    state = WorkflowState(workflow_id="workflow-001")

    state.transition_status(WorkflowStatus.RUNNING)
    state.advance_stage(StageStatus.ARCHITECTURE)

    assert state.status == WorkflowStatus.RUNNING
    assert state.stage == StageStatus.ARCHITECTURE


def test_architecture_and_final_approval_decisions():
    state = WorkflowState(workflow_id="workflow-001")

    state.transition_status(WorkflowStatus.WAITING_APPROVAL)
    state.set_requirements_approval(ApprovalDecision.APPROVED)
    state.advance_stage(StageStatus.ARCHITECTURE)
    state.transition_status(WorkflowStatus.WAITING_ARCHITECTURE_APPROVAL)
    state.approve_architecture()
    assert state.architecture_approval == ApprovalDecision.APPROVED

    state.reject_architecture()
    assert state.architecture_approval == ApprovalDecision.REJECTED
    state.approve_architecture()
    assert state.architecture_approval == ApprovalDecision.APPROVED

    state.advance_stage(StageStatus.IMPLEMENTATION)
    state.advance_stage(StageStatus.QA)
    state.advance_stage(StageStatus.REVIEW)
    state.transition_status(WorkflowStatus.WAITING_FINAL_APPROVAL)
    state.approve_final()
    assert state.final_approval == ApprovalDecision.APPROVED

    state.reject_final()
    assert state.final_approval == ApprovalDecision.REJECTED


@pytest.mark.parametrize(
    ("stage", "status", "final_approval"),
    [
        (StageStatus.REQUIREMENTS, WorkflowStatus.PENDING, ApprovalDecision.APPROVED),
        (StageStatus.REVIEW, WorkflowStatus.RUNNING, ApprovalDecision.APPROVED),
        (StageStatus.COMPLETED, WorkflowStatus.WAITING_APPROVAL, ApprovalDecision.PENDING),
        (StageStatus.COMPLETED, WorkflowStatus.PENDING, ApprovalDecision.REJECTED),
    ],
)
def test_completion_rejects_unready_states(stage, status, final_approval):
    state = WorkflowState(
        workflow_id="workflow-001",
        stage=stage,
        status=status,
        final_approval=final_approval,
    )

    with pytest.raises(ValueError, match="completion"):
        state.mark_completed()


def test_completion_accepts_completed_stage_and_final_approval():
    state = WorkflowState(
        workflow_id="workflow-001",
        stage=StageStatus.COMPLETED,
        status=WorkflowStatus.RUNNING,
        final_approval=ApprovalDecision.APPROVED,
    )

    state.mark_completed()

    assert state.status == WorkflowStatus.COMPLETED


@pytest.mark.parametrize(
    ("from_stage", "to_stage"),
    [
        (StageStatus.REQUIREMENTS, StageStatus.IMPLEMENTATION),
        (StageStatus.ARCHITECTURE, StageStatus.QA),
        (StageStatus.IMPLEMENTATION, StageStatus.REQUIREMENTS),
        (StageStatus.QA, StageStatus.REVIEW),
        (StageStatus.REVIEW, StageStatus.COMPLETED),
    ],
)
def test_advance_stage_rejects_skipped_backwards_and_nonadjacent_transitions(
    from_stage, to_stage
):
    state = WorkflowState(workflow_id="workflow-001", stage=from_stage)
    stages = [
        StageStatus.REQUIREMENTS,
        StageStatus.ARCHITECTURE,
        StageStatus.IMPLEMENTATION,
        StageStatus.QA,
        StageStatus.REVIEW,
        StageStatus.COMPLETED,
    ]
    index_from = stages.index(from_stage)
    index_to = stages.index(to_stage)

    if index_to != index_from + 1:
        with pytest.raises(ValueError, match="adjacent"):
            state.advance_stage(to_stage)
    else:
        state.advance_stage(to_stage)


def test_advance_stage_accepts_only_one_adjacent_step():
    state = WorkflowState(workflow_id="workflow-001")

    state.advance_stage(StageStatus.ARCHITECTURE)
    state.advance_stage(StageStatus.IMPLEMENTATION)

    with pytest.raises(ValueError, match="adjacent"):
        state.advance_stage(StageStatus.IMPLEMENTATION)


def test_architecture_approval_requires_architecture_waiting_status():
    state = WorkflowState(
        workflow_id="workflow-001",
        stage=StageStatus.ARCHITECTURE,
        status=WorkflowStatus.RUNNING,
    )

    with pytest.raises(ValueError, match="architecture approval"):
        state.approve_architecture()
    assert state.architecture_approval == ApprovalDecision.PENDING


def test_architecture_approval_rejects_requirements_stage_and_completed_state():
    requirements = WorkflowState(
        workflow_id="requirements",
        stage=StageStatus.REQUIREMENTS,
        status=WorkflowStatus.WAITING_ARCHITECTURE_APPROVAL,
    )
    completed = WorkflowState(
        workflow_id="completed",
        stage=StageStatus.COMPLETED,
        status=WorkflowStatus.COMPLETED,
        final_approval=ApprovalDecision.APPROVED,
    )

    with pytest.raises(ValueError, match="architecture approval"):
        requirements.approve_architecture()
    with pytest.raises(ValueError, match="architecture approval"):
        completed.approve_architecture()


def test_architecture_approval_rejects_skipping_requirements_approval():
    state = WorkflowState(
        workflow_id="workflow-001",
        stage=StageStatus.ARCHITECTURE,
        status=WorkflowStatus.WAITING_ARCHITECTURE_APPROVAL,
    )

    with pytest.raises(ValueError, match="approved requirements"):
        state.approve_architecture()
    assert state.architecture_approval == ApprovalDecision.PENDING


def test_final_approval_requires_review_waiting_status():
    state = WorkflowState(
        workflow_id="workflow-001",
        stage=StageStatus.IMPLEMENTATION,
        status=WorkflowStatus.WAITING_FINAL_APPROVAL,
    )

    with pytest.raises(ValueError, match="final approval"):
        state.approve_final()
    assert state.final_approval == ApprovalDecision.PENDING


def test_final_approval_rejects_completed_state():
    state = WorkflowState(
        workflow_id="workflow-001",
        stage=StageStatus.COMPLETED,
        status=WorkflowStatus.COMPLETED,
        final_approval=ApprovalDecision.APPROVED,
    )

    with pytest.raises(ValueError, match="final approval"):
        state.reject_final()


def test_final_approval_rejects_skipping_architecture_approval():
    state = WorkflowState(
        workflow_id="workflow-001",
        stage=StageStatus.REVIEW,
        status=WorkflowStatus.WAITING_FINAL_APPROVAL,
    )

    with pytest.raises(ValueError, match="approved architecture"):
        state.approve_final()
    assert state.final_approval == ApprovalDecision.PENDING


def test_requirements_approval_requires_requirements_waiting_status():
    state = WorkflowState(
        workflow_id="workflow-001",
        stage=StageStatus.ARCHITECTURE,
        status=WorkflowStatus.WAITING_APPROVAL,
    )

    with pytest.raises(ValueError, match="requirements approval"):
        state.set_requirements_approval(ApprovalDecision.APPROVED)
    assert state.requirements_approval == ApprovalDecision.PENDING


def test_requirements_approval_rejects_completed_state():
    state = WorkflowState(
        workflow_id="workflow-001",
        stage=StageStatus.COMPLETED,
        status=WorkflowStatus.COMPLETED,
        final_approval=ApprovalDecision.APPROVED,
    )

    with pytest.raises(ValueError, match="requirements approval"):
        state.set_requirements_approval(ApprovalDecision.APPROVED)


def test_mark_failed_validates_transition_before_mutating_error_details():
    state = WorkflowState(
        workflow_id="workflow-001",
        status=WorkflowStatus.COMPLETED,
        stage=StageStatus.COMPLETED,
        final_approval=ApprovalDecision.APPROVED,
        error_details={"existing": "error"},
    )

    with pytest.raises(ValueError, match="workflow status transition"):
        state.mark_failed({"new": "error"})

    assert state.error_details == {"existing": "error"}


def test_state_json_round_trip_and_atomic_save(tmp_path):
    state = WorkflowState(workflow_id="workflow-001")
    state.transition_status(WorkflowStatus.RUNNING)
    state.advance_stage(StageStatus.ARCHITECTURE)
    state.advance_stage(StageStatus.IMPLEMENTATION)
    state.test_results = {"pytest": {"exit_code": 0}}
    state.retry_count = 2
    state.artifact_paths = {"requirements": "artifacts/requirements.md"}

    path = tmp_path / "workflow-001.json"
    save_state(state, path)

    loaded = load_state(path)
    assert loaded == state
    assert json.loads(path.read_text(encoding="utf-8"))["workflow_id"] == "workflow-001"


def test_find_resumable_state(tmp_path):
    resumable = WorkflowState(workflow_id="resumable")
    resumable.transition_status(WorkflowStatus.RUNNING)
    completed = WorkflowState(
        workflow_id="completed",
        stage=StageStatus.COMPLETED,
        final_approval=ApprovalDecision.APPROVED,
    )
    completed.transition_status(WorkflowStatus.COMPLETED)

    save_state(resumable, tmp_path)
    save_state(completed, tmp_path)

    assert find_resumable_state(tmp_path, "resumable") == resumable
    assert find_resumable_state(tmp_path) == resumable
    assert find_resumable_state(tmp_path, "completed") is None
