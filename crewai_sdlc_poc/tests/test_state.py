import json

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

    state.approve_architecture()
    assert state.architecture_approval == ApprovalDecision.APPROVED

    state.reject_architecture()
    assert state.architecture_approval == ApprovalDecision.REJECTED

    state.approve_final()
    assert state.final_approval == ApprovalDecision.APPROVED

    state.reject_final()
    assert state.final_approval == ApprovalDecision.REJECTED


def test_state_json_round_trip_and_atomic_save(tmp_path):
    state = WorkflowState(workflow_id="workflow-001")
    state.transition_status(WorkflowStatus.RUNNING)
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
    completed = WorkflowState(workflow_id="completed")
    completed.transition_status(WorkflowStatus.COMPLETED)

    save_state(resumable, tmp_path)
    save_state(completed, tmp_path)

    assert find_resumable_state(tmp_path, "resumable") == resumable
    assert find_resumable_state(tmp_path) == resumable
    assert find_resumable_state(tmp_path, "completed") is None
