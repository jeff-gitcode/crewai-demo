import json

from crewai import BaseLLM, Crew, Process, Task

from crewai_app.sdlc.agents import build_agent
from crewai_app.sdlc.models import CampaignState, Stage, StageArtifact
from crewai_app.sdlc.roles import roles_for_stage
from crewai_app.sdlc.tools import build_implement_tools, build_repo_tools

READ_TOOL_STAGES = {Stage.DISCOVER, Stage.SPECIFY, Stage.PLAN}

STAGE_TASKS = {
    Stage.DISCOVER: "Inspect the repository and produce evidence for entry points, call chains, dependencies, affected files, tests, unknowns, and technical debt.",
    Stage.SPECIFY: "Produce current-state, target-state, and gap specifications with testable acceptance criteria and risks.",
    Stage.PLAN: "Produce an ordered implementation plan with files, tests, migration, rollback, prerequisites, and evidence commands.",
    Stage.BACKLOG: "Produce one authorized SDD ticket from the approved specification and plan. Do not create or mutate GitHub resources.",
    Stage.IMPLEMENT: "Implement the approved plan test-first with repo_write on the feature branch. Open a pull request only through create_pull_request. Report only writes the tool confirmed.",
    Stage.TEST: "Define and interpret unit, integration, lint, format, audit, container, and smoke checks from observed evidence.",
    Stage.CICD: "Describe the minimal CI/CD change and distinguish local verification from a pushed GitHub Actions run.",
    Stage.REVIEW: "Review the final revision for requirement coverage, security, architecture, tests, rollback, and deliver a Go, Conditional Go, or No-Go decision.",
    Stage.PREPARE_DEPLOYMENT: "Prepare but do not apply deployment resources, secrets, migration, rollback, health, and stop criteria.",
    Stage.DEPLOY: "Plan only the explicitly approved deployment and verification operations; do not claim apply or rollout success without evidence.",
}


def build_stage_crew(stage: Stage, state: CampaignState, llm: BaseLLM | str) -> Crew:
    if stage in READ_TOOL_STAGES:
        tools = build_repo_tools(state.repository)
    elif stage is Stage.IMPLEMENT:
        tools = build_implement_tools(state.repository, state.approvals)
    else:
        tools = []
    agent = build_agent(stage.value, llm, tools)
    task = Task(
        name=f"{stage.value}-artifact",
        description=(
            f"{STAGE_TASKS[stage]}\n"
            f"Roles covered: {', '.join(roles_for_stage(stage)) or 'none'}.\n\n"
            f"Feature: {{feature}}\nRepository: {{repository}}\n"
            f"Constraints: {{constraints}}\nCompletion criteria: {{criteria}}\n"
            "Approvals granted: {approvals}\n"
            "Prior stage evidence (approved inputs and verified results):\n"
            "{prior_evidence}\n\n"
            "Never fabricate command results, approvals, commits, PRs, card states, "
            "credentials, or deployment evidence. Keep the output scoped to this stage."
        ),
        expected_output=(
            "A structured StageArtifact with a concise summary, evidence, risks, "
            "next stage, stop reason, and a decision."
        ),
        agent=agent,
        output_pydantic=StageArtifact,
        markdown=True,
    )
    crew = Crew(
        name=f"jeff-sdlc-{stage.value}",
        agents=[agent],
        tasks=[task],
        process=Process.sequential,
        verbose=False,
        cache=False,
        checkpoint=False,
        tracing=False,
    )
    return crew


def crew_inputs(state: CampaignState) -> dict[str, str]:
    return {
        "feature": state.feature,
        "repository": state.repository,
        "constraints": "; ".join(state.constraints),
        "criteria": "; ".join(state.completion_criteria),
        "approvals": ", ".join(state.approvals) or "none",
        "prior_evidence": json.dumps(state.evidence, indent=2) or "none",
    }
