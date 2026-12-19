"""Typed state models for the CrewAI SDLC workflow."""

from enum import Enum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field


class WorkflowStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    WAITING_APPROVAL = "waiting_approval"
    WAITING_ARCHITECTURE_APPROVAL = "waiting_architecture_approval"
    WAITING_FINAL_APPROVAL = "waiting_final_approval"
    COMPLETED = "completed"
    FAILED = "failed"


class StageStatus(str, Enum):
    REQUIREMENTS = "requirements"
    ARCHITECTURE = "architecture"
    IMPLEMENTATION = "implementation"
    QA = "qa"
    REVIEW = "review"
    COMPLETED = "completed"


class ApprovalDecision(str, Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class WorkflowState(BaseModel):
    model_config = ConfigDict(validate_assignment=True)

    workflow_id: str = Field(default_factory=lambda: str(uuid4()))
    stage: StageStatus = StageStatus.REQUIREMENTS
    status: WorkflowStatus = WorkflowStatus.PENDING
    requirements_approval: ApprovalDecision = ApprovalDecision.PENDING
    architecture_approval: ApprovalDecision = ApprovalDecision.PENDING
    final_approval: ApprovalDecision = ApprovalDecision.PENDING
    implementation_status: str = "pending"
    test_results: dict[str, Any] = Field(default_factory=dict)
    retry_count: int = Field(default=0, ge=0)
    review_result: dict[str, Any] = Field(default_factory=dict)
    error_details: Any | None = None
    artifact_paths: dict[str, str] = Field(default_factory=dict)

    def transition_status(self, status: WorkflowStatus | str) -> "WorkflowState":
        """Move to an explicit workflow status."""
        target = WorkflowStatus(status)
        if target == self.status:
            return self

        waiting_statuses = {
            WorkflowStatus.WAITING_APPROVAL,
            WorkflowStatus.WAITING_ARCHITECTURE_APPROVAL,
            WorkflowStatus.WAITING_FINAL_APPROVAL,
        }
        allowed = {
            WorkflowStatus.PENDING: {
                WorkflowStatus.RUNNING,
                WorkflowStatus.FAILED,
                WorkflowStatus.COMPLETED,
                *waiting_statuses,
            },
            WorkflowStatus.RUNNING: {
                WorkflowStatus.PENDING,
                WorkflowStatus.FAILED,
                WorkflowStatus.COMPLETED,
                *waiting_statuses,
            },
            **{
                waiting_status: {
                    WorkflowStatus.PENDING,
                    WorkflowStatus.RUNNING,
                    WorkflowStatus.FAILED,
                    WorkflowStatus.COMPLETED,
                }
                for waiting_status in waiting_statuses
            },
            WorkflowStatus.COMPLETED: set(),
            WorkflowStatus.FAILED: set(),
        }
        if target not in allowed.get(self.status, set()):
            raise ValueError(
                f"invalid workflow status transition: {self.status.value} -> {target.value}"
            )
        self.status = target
        return self

    def transition(self, status: WorkflowStatus | str) -> "WorkflowState":
        return self.transition_status(status)

    def set_status(self, status: WorkflowStatus | str) -> "WorkflowState":
        return self.transition_status(status)

    def mark_running(self) -> "WorkflowState":
        return self.transition_status(WorkflowStatus.RUNNING)

    def mark_waiting_approval(self) -> "WorkflowState":
        return self.transition_status(WorkflowStatus.WAITING_APPROVAL)

    def mark_completed(self) -> "WorkflowState":
        return self.transition_status(WorkflowStatus.COMPLETED)

    def mark_failed(self, details: Any = None) -> "WorkflowState":
        if details is not None:
            self.set_error(details)
        return self.transition_status(WorkflowStatus.FAILED)

    def advance_stage(self, stage: StageStatus | str) -> "WorkflowState":
        """Advance to a named workflow stage."""
        target = StageStatus(stage)
        stages = [
            StageStatus.REQUIREMENTS,
            StageStatus.ARCHITECTURE,
            StageStatus.IMPLEMENTATION,
            StageStatus.QA,
            StageStatus.REVIEW,
            StageStatus.COMPLETED,
        ]
        if target not in stages:
            raise ValueError(f"invalid workflow stage: {stage}")
        if stages.index(target) < stages.index(self.stage):
            raise ValueError(
                f"invalid stage transition: {self.stage.value} -> {target.value}"
            )
        self.stage = target
        return self

    def set_stage(self, stage: StageStatus | str) -> "WorkflowState":
        return self.advance_stage(stage)

    def set_architecture_approval(
        self, decision: ApprovalDecision | str
    ) -> "WorkflowState":
        self.architecture_approval = ApprovalDecision(decision)
        return self

    def approve_architecture(self) -> "WorkflowState":
        return self.set_architecture_approval(ApprovalDecision.APPROVED)

    def reject_architecture(self) -> "WorkflowState":
        return self.set_architecture_approval(ApprovalDecision.REJECTED)

    def set_final_approval(self, decision: ApprovalDecision | str) -> "WorkflowState":
        self.final_approval = ApprovalDecision(decision)
        return self

    def approve_final(self) -> "WorkflowState":
        return self.set_final_approval(ApprovalDecision.APPROVED)

    def reject_final(self) -> "WorkflowState":
        return self.set_final_approval(ApprovalDecision.REJECTED)

    def set_requirements_approval(
        self, decision: ApprovalDecision | str
    ) -> "WorkflowState":
        self.requirements_approval = ApprovalDecision(decision)
        return self

    def increment_retry(self) -> "WorkflowState":
        self.retry_count += 1
        return self

    def set_error(self, details: Any) -> "WorkflowState":
        self.error_details = details
        return self

    def clear_error(self) -> "WorkflowState":
        self.error_details = None
        return self

