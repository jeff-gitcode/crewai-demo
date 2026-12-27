"""Persistent explicit architecture and final approval actions."""

from pathlib import Path

from ..state import ApprovalDecision, StageStatus, WorkflowState, WorkflowStatus
from ..storage import load_state, save_state


def _normalize_kind(kind: str) -> str:
    normalized = str(kind).strip().lower().replace("-", "_")
    if normalized in {"architecture", "architecture_decision", "architectureapproval"}:
        return "architecture"
    if normalized in {"final", "final_decision", "finalapproval"}:
        return "final"
    raise ValueError("approval kind must be architecture or final")


def _normalize_action(action: str) -> str:
    if hasattr(action, "value"):
        action = action.value
    normalized = str(action).strip().upper()
    if normalized == "APPROVED":
        normalized = "APPROVE"
    elif normalized == "REJECTED":
        normalized = "REJECT"
    if normalized not in {"APPROVE", "REJECT"}:
        raise ValueError("approval action must be APPROVE or REJECT")
    return normalized


def apply_rejection(
    state: WorkflowState,
    feedback: str,
    *,
    final: bool,
) -> WorkflowState:
    """The single validated entry point for rejecting an architecture or final gate.

    A rejection never completes or advances the workflow. It records the user's
    feedback, marks the decision REJECTED, and requeues the gate for revision.
    """
    feedback = str(feedback or "").strip()
    if not feedback:
        raise ValueError("rejection feedback is required")

    if final:
        if state.stage != StageStatus.REVIEW:
            raise ValueError("final rejection requires the review stage")
        if state.status != WorkflowStatus.WAITING_FINAL_APPROVAL:
            raise ValueError("final rejection requires a matching waiting status")
        state.final_approval = ApprovalDecision.REJECTED
        gate = "final"
    else:
        if state.stage != StageStatus.ARCHITECTURE:
            raise ValueError("architecture rejection requires the architecture stage")
        if state.status != WorkflowStatus.WAITING_ARCHITECTURE_APPROVAL:
            raise ValueError("architecture rejection requires a matching waiting status")
        state.architecture_approval = ApprovalDecision.REJECTED
        gate = "architecture"

    state.transition_status(WorkflowStatus.RUNNING)
    state.error_details = {
        "revision_required": True,
        "gate": gate,
        "feedback": feedback,
    }
    return state


def apply_approval(
    state: WorkflowState | str | Path,
    approval_type: str = "architecture",
    action: str = "APPROVE",
    state_path: str | Path | None = None,
    feedback: str = "Rejected; revision required.",
    **kwargs,
) -> WorkflowState:
    """Apply one explicit approval action and atomically persist workflow state."""
    kind = kwargs.pop("kind", kwargs.pop("approval_kind", approval_type))
    decision = kwargs.pop("decision", kwargs.pop("approval_action", action))
    destination = kwargs.pop("path", kwargs.pop("persistence_path", state_path))
    feedback = kwargs.pop("rejection_feedback", feedback)
    if kwargs:
        unexpected = next(iter(kwargs))
        raise TypeError(f"unexpected keyword argument: {unexpected}")

    # Support both apply_approval(state, "APPROVE", "architecture") and
    # apply_approval(state, "architecture", "APPROVE").
    if str(kind).upper() in {"APPROVE", "REJECT"} and str(decision).lower() in {
        "architecture",
        "final",
    }:
        kind, decision = decision, kind

    normalized_kind = _normalize_kind(str(kind))
    normalized_action = _normalize_action(str(decision))

    if isinstance(state, (str, Path)):
        source_path = Path(state)
        state = load_state(source_path)
        if destination is None:
            destination = source_path
    if not isinstance(state, WorkflowState):
        raise TypeError("state must be a WorkflowState or state JSON path")

    approval_decision = (
        ApprovalDecision.APPROVED
        if normalized_action == "APPROVE"
        else ApprovalDecision.REJECTED
    )

    if normalized_action == "REJECT":
        apply_rejection(state, feedback, final=(normalized_kind == "final"))
    elif normalized_kind == "architecture":
        state.set_architecture_approval(approval_decision)
    else:
        state.set_final_approval(approval_decision)

    if destination is not None:
        save_state(state, Path(destination))

    return state
