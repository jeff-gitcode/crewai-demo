from dataclasses import dataclass
from itertools import pairwise
from typing import Literal

from crewai_app.sdlc.models import CampaignState, Stage, StageArtifact

STAGE_ORDER = tuple(Stage)
NEXT_STAGE = dict(pairwise(STAGE_ORDER))
APPROVALS_REQUIRED_BEFORE = {
    Stage.PLAN: ("specification",),
    Stage.BACKLOG: ("implementation_plan", "backlog"),
    Stage.IMPLEMENT: ("implementation_plan",),
    Stage.DEPLOY: ("deployment",),
}


@dataclass(frozen=True)
class Gate:
    name: str | None = None
    reason: str | None = None


def prerequisite_gate(stage: Stage, state: CampaignState) -> Gate:
    position = STAGE_ORDER.index(stage)
    if (
        state.execution_mode != "stage-only"
        and position
        and STAGE_ORDER[position - 1].value not in state.completed_stages
    ):
        previous = STAGE_ORDER[position - 1].value
        return Gate(previous, f"{stage.value} requires completed {previous} stage")
    approvals = APPROVALS_REQUIRED_BEFORE.get(stage, ())
    missing = [approval for approval in approvals if approval not in state.approvals]
    if missing:
        return Gate(
            ",".join(missing),
            f"{stage.value} requires explicit approval: {', '.join(missing)}",
        )
    if stage is Stage.REVIEW and (
        not state.final_revision or not state.current_revision
    ):
        return Gate(
            "current_revision",
            "Both final and current revisions must be recorded",
        )
    if stage is Stage.REVIEW and state.final_revision != state.current_revision:
        return Gate(
            "stale_review",
            "The reviewed revision does not match the current revision",
        )
    if stage is Stage.DEPLOY and state.review_decision != "Go":
        return Gate("review_go", "Deployment requires a final Go review")
    if stage is Stage.DEPLOY and not state.target_environment:
        return Gate("target_environment", "Deployment target is not confirmed")
    return Gate()


def next_stage(stage: Stage) -> Stage | None:
    return NEXT_STAGE.get(stage)


def blocked_artifact(stage: Stage, reason: str) -> StageArtifact:
    return StageArtifact(
        summary=f"{stage.value} is blocked",
        risks=[reason],
        next_stage=stage.value,
        stop_reason=reason,
        decision="blocked",
    )


def kanban_sequence(
    stage: Stage, state: CampaignState, phase: Literal["entry", "completion"]
) -> list[str]:
    if phase == "entry":
        return ["Ready", "In progress"] if stage is Stage.IMPLEMENT else []
    if stage is Stage.REVIEW and state.review_decision == "Go":
        return ["Done"]
    if stage in {Stage.TEST, Stage.CICD}:
        return ["In review"]
    if stage is Stage.BACKLOG:
        return ["Backlog"]
    return []
