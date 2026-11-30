from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field


class Stage(str, Enum):
    DISCOVER = "discover"
    SPECIFY = "specify"
    PLAN = "plan"
    BACKLOG = "backlog"
    IMPLEMENT = "implement"
    TEST = "test"
    CICD = "cicd"
    REVIEW = "review"
    PREPARE_DEPLOYMENT = "prepare_deployment"
    DEPLOY = "deploy"


class CampaignState(BaseModel):
    feature: str = ""
    repository: str = "."
    requested_stage: Stage = Stage.DISCOVER
    execution_mode: Literal["step-by-step", "full", "stage-only"] = "step-by-step"
    target_environment: str | None = None
    ticket_url: str | None = None
    project_owner: str | None = None
    project_number: int | None = None
    project_item_id: str | None = None
    project_id: str | None = None
    status_field_id: str | None = None
    status_option_ids: dict[str, str] = Field(default_factory=dict)
    kanban_status: str | None = None
    campaign_path: str | None = None
    base_revision: str | None = None
    current_revision: str | None = None
    completion_criteria: list[str] = Field(default_factory=list)
    constraints: list[str] = Field(default_factory=list)
    approvals: list[str] = Field(default_factory=list)
    completed_stages: list[str] = Field(default_factory=list)
    evidence: dict[str, list[str]] = Field(default_factory=dict)
    final_revision: str | None = None
    review_decision: Literal["Go", "Conditional Go", "No-Go"] | None = None
    accepted: bool = False


class StageArtifact(BaseModel):
    summary: str
    evidence: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    next_stage: str
    stop_reason: str
    decision: Literal["continue", "blocked", "go", "conditional_go", "no_go"] = (
        "continue"
    )


class StageResult(BaseModel):
    stage: Stage
    status: Literal["prepared", "completed", "blocked"]
    artifact: StageArtifact
    checkpoint: str
    kanban_target: str | None = None
    kanban_sequence: list[str] = Field(default_factory=list)
    revision_bound: bool = False
