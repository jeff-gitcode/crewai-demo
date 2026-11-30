import json
from pathlib import Path
from typing import Any

from crewai.flow import Flow, listen, start
from pydantic import PrivateAttr

from crewai_app.config import get_status
from crewai_app.sdlc.crews import build_stage_crew, crew_inputs
from crewai_app.sdlc.deploy import MOCK_ENVIRONMENT, mock_deploy_artifact
from crewai_app.sdlc.kanban import KANBAN_APPROVAL, move_card
from crewai_app.sdlc.models import CampaignState, Stage, StageArtifact, StageResult
from crewai_app.sdlc.policy import (
    blocked_artifact,
    kanban_sequence,
    next_stage,
    prerequisite_gate,
)


class SdlcFlow(Flow[CampaignState]):
    _llm: Any = PrivateAttr(default=None)
    _run_agent: bool = PrivateAttr(default=False)

    def __init__(self, **data: Any):
        llm = data.pop("llm", None)
        run_agent = data.pop("run_agent", False)
        super().__init__(**data)
        self._llm = llm
        self._run_agent = run_agent or llm is not None

    @start()
    def load_campaign(self) -> CampaignState:
        if not self.state.feature:
            raise ValueError("feature is required")
        if not self.state.repository:
            raise ValueError("repository is required")
        return self.state

    @listen(load_campaign)
    def run_stage(self, state: CampaignState) -> StageResult:
        stage = state.requested_stage
        gate = prerequisite_gate(stage, state)
        checkpoint = checkpoint_path(state)
        if gate.reason:
            result = StageResult(
                stage=stage,
                status="blocked",
                artifact=blocked_artifact(stage, gate.reason),
                checkpoint=str(checkpoint),
                kanban_target=None,
                revision_bound=False,
            )
            save_checkpoint(state, result, checkpoint)
            return result

        entry_sequence = kanban_sequence(stage, state, "entry")
        if stage is Stage.DEPLOY and state.target_environment == MOCK_ENVIRONMENT:
            state.completed_stages = list(
                dict.fromkeys([*state.completed_stages, stage.value])
            )
            result = StageResult(
                stage=stage,
                status="completed",
                artifact=mock_deploy_artifact(state),
                checkpoint=str(checkpoint),
                kanban_target=None,
                kanban_sequence=[],
                revision_bound=state.final_revision is not None,
            )
            save_checkpoint(state, result, checkpoint)
            return result
        if not self._run_agent:
            preparation_sequence = ["Ready"] if stage is Stage.IMPLEMENT else []
            artifact = StageArtifact(
                summary=f"{stage.value} crew configured; agent kickoff not requested",
                next_stage=next_stage(stage).value
                if next_stage(stage)
                else stage.value,
                stop_reason="Run with --run-agent after provider configuration",
                decision="blocked",
            )
            result = StageResult(
                stage=stage,
                status="prepared",
                artifact=artifact,
                checkpoint=str(checkpoint),
                kanban_target=preparation_sequence[-1]
                if preparation_sequence
                else None,
                kanban_sequence=preparation_sequence,
                revision_bound=False,
            )
            save_checkpoint(state, result, checkpoint)
            return result

        if self._llm is None:
            status = get_status()
            if not status.ready_for_llm_run:
                artifact = StageArtifact(
                    summary=f"{stage.value} crew is configured but no provider model is ready",
                    risks=[
                        "Set MODEL and the matching provider credential before LLM kickoff."
                    ],
                    next_stage=next_stage(stage).value
                    if next_stage(stage)
                    else stage.value,
                    stop_reason="CrewAI provider configuration is incomplete",
                    decision="blocked",
                )
                result = StageResult(
                    stage=stage,
                    status="prepared",
                    artifact=artifact,
                    checkpoint=str(checkpoint),
                    kanban_target=None,
                    kanban_sequence=[],
                    revision_bound=False,
                )
                save_checkpoint(state, result, checkpoint)
                return result
            llm = status.model
        else:
            llm = self._llm

        crew = build_stage_crew(stage, state, llm)
        output = crew.kickoff(inputs=crew_inputs(state))
        artifact = output.pydantic
        if not isinstance(artifact, StageArtifact):
            raise TypeError("CrewAI stage crew did not return StageArtifact")
        if artifact.decision == "blocked":
            result = StageResult(
                stage=stage,
                status="blocked",
                artifact=artifact,
                checkpoint=str(checkpoint),
                kanban_target=None,
                kanban_sequence=[],
                revision_bound=state.final_revision is not None,
            )
            save_checkpoint(state, result, checkpoint)
            return result

        if stage.value not in state.evidence or not state.evidence[stage.value]:
            artifact = artifact.model_copy(
                update={
                    "decision": "blocked",
                    "stop_reason": (
                        "Stage crew output is only a proposal; independently verified "
                        "stage evidence is required before completion"
                    ),
                    "risks": [
                        *artifact.risks,
                        "No externally verified stage evidence was supplied.",
                    ],
                }
            )
            result = StageResult(
                stage=stage,
                status="prepared",
                artifact=artifact,
                checkpoint=str(checkpoint),
                kanban_target=None,
                kanban_sequence=[],
                revision_bound=state.final_revision is not None,
            )
            save_checkpoint(state, result, checkpoint)
            return result

        if stage is Stage.REVIEW:
            if not state.final_revision:
                blocked = blocked_artifact(
                    stage, "Review cannot complete without a final revision"
                )
                result = StageResult(
                    stage=stage,
                    status="blocked",
                    artifact=blocked,
                    checkpoint=str(checkpoint),
                    kanban_target=None,
                    kanban_sequence=[],
                    revision_bound=False,
                )
                save_checkpoint(state, result, checkpoint)
                return result
            revision_evidence = state.evidence.get(Stage.REVIEW.value, [])
            if not any(
                state.final_revision in evidence for evidence in revision_evidence
            ):
                blocked = blocked_artifact(
                    stage,
                    "Review evidence is not bound to the final revision",
                )
                result = StageResult(
                    stage=stage,
                    status="blocked",
                    artifact=blocked,
                    checkpoint=str(checkpoint),
                    kanban_target=None,
                    kanban_sequence=[],
                    revision_bound=False,
                )
                save_checkpoint(state, result, checkpoint)
                return result
            state.review_decision = {
                "go": "Go",
                "conditional_go": "Conditional Go",
                "no_go": "No-Go",
            }.get(artifact.decision)
        completed = list(dict.fromkeys([*state.completed_stages, stage.value]))
        state.completed_stages = completed
        sequence = kanban_sequence(stage, state, "completion")
        if sequence:
            _move_card(state, sequence[-1])
        result = StageResult(
            stage=stage,
            status="completed",
            artifact=artifact,
            checkpoint=str(checkpoint),
            kanban_target=sequence[-1]
            if sequence
            else entry_sequence[-1]
            if entry_sequence
            else None,
            kanban_sequence=sequence or entry_sequence,
            revision_bound=state.final_revision is not None,
        )
        save_checkpoint(state, result, checkpoint)
        return result


def _move_card(state: CampaignState, status: str) -> None:
    """Move the campaign card only when kanban_move is approved and board IDs are known."""
    option_id = state.status_option_ids.get(status)
    required = [
        state.project_owner,
        state.project_number,
        state.project_id,
        state.project_item_id,
        state.status_field_id,
        option_id,
    ]
    if not all(value is not None for value in required):
        return
    if KANBAN_APPROVAL not in state.approvals:
        return
    move_card(
        owner=state.project_owner,
        project_number=state.project_number,
        project_id=state.project_id,
        item_id=state.project_item_id,
        field_id=state.status_field_id,
        option_id=option_id,
        status=status,
        approvals=state.approvals,
    )
    state.kanban_status = status


def run_full(state: CampaignState, **flow_kwargs: Any) -> StageResult:
    """Run stages in order from the requested stage, stopping at the first
    stage that is not completed (blocked by a gate or missing approval)."""
    while True:
        flow = SdlcFlow(initial_state=state, **flow_kwargs)
        result = flow.kickoff()
        if result.status != "completed":
            return result
        following = next_stage(result.stage)
        if following is None:
            return result
        state = flow.state.model_copy(update={"requested_stage": following})


def checkpoint_path(state: CampaignState) -> Path:
    slug = "".join(
        character if character.isalnum() else "-" for character in state.feature
    )
    slug = "-".join(part for part in slug.lower().split("-") if part)
    return Path(".checkpoints/crewai-sdlc") / f"{slug or 'campaign'}.json"


def save_checkpoint(state: CampaignState, result: StageResult, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "campaign": state.model_dump(mode="json"),
        "result": result.model_dump(mode="json"),
    }
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
