"""Structured stage tasks, output models, and stage crews for the SDLC workflow.

Descriptions use placeholders (``{objective}``, ``{requirements}``, ``{design}``,
``{implementation}``, ``{tests}``, ``{failure_evidence}``) that CrewAI fills from kickoff
inputs. Upstream artifact content is passed explicitly through these placeholders and never
through CrewAI ``context``, which would reuse stale outputs across kickoffs. Avoid literal
braces in these strings.
"""

from dataclasses import dataclass
from typing import Literal

from crewai import Crew, Process, Task
from pydantic import BaseModel, Field

from crewai_sdlc_poc.agents import AgentRoster
from crewai_sdlc_poc.policies.review_policy import blocking_findings


class SourceFile(BaseModel):
    path: str = Field(description="Workspace-relative file path.")
    content: str = Field(description="Complete file content.")


class RequirementsOutput(BaseModel):
    summary: str
    functional_requirements: list[str] = Field(min_length=1)
    acceptance_criteria: list[str] = Field(min_length=1)


class ApiEndpoint(BaseModel):
    method: str
    path: str
    description: str
    success_status: int
    error_statuses: list[int] = Field(default_factory=list)


class DesignOutput(BaseModel):
    summary: str
    endpoints: list[ApiEndpoint] = Field(min_length=1)
    data_models: list[str] = Field(min_length=1)
    error_handling: list[str] = Field(min_length=1)


class ImplementationOutput(BaseModel):
    summary: str
    files: list[SourceFile] = Field(min_length=1)


class GeneratedTestsOutput(BaseModel):
    files: list[SourceFile] = Field(min_length=1)
    covered_acceptance_criteria: list[str] = Field(min_length=1)


class RepairOutput(BaseModel):
    root_cause: str
    files: list[SourceFile] = Field(min_length=1)


class ReviewFinding(BaseModel):
    severity: Literal["critical", "blocking", "major", "minor"]
    location: str
    description: str


class ReviewOutput(BaseModel):
    summary: str
    findings: list[ReviewFinding] = Field(default_factory=list)

    @property
    def has_blocking_findings(self) -> bool:
        return bool(blocking_findings(self.findings))


@dataclass(frozen=True)
class StageTasks:
    requirements: Task
    design: Task
    implementation: Task
    qa: Task
    repair: Task
    review: Task


@dataclass(frozen=True)
class StageCrews:
    requirements: Crew
    architecture: Crew
    implementation: Crew
    qa: Crew
    review: Crew


def build_stage_tasks(agents: AgentRoster) -> StageTasks:
    """Build the default FastAPI stage tasks (backward-compatible profile wrapper)."""
    from crewai_sdlc_poc.profiles import get_profile

    return get_profile().build_tasks(agents)


def build_stage_crews(agents: AgentRoster, tasks: StageTasks) -> StageCrews:
    """Create one sequential crew per workflow stage; the Flow sequences the stages."""
    return StageCrews(
        requirements=_single_task_crew(agents.product_owner, tasks.requirements),
        architecture=_single_task_crew(agents.software_architect, tasks.design),
        implementation=_single_task_crew(agents.backend_developer, tasks.implementation),
        qa=_single_task_crew(agents.qa_engineer, tasks.qa),
        review=_single_task_crew(agents.code_reviewer, tasks.review),
    )


def _single_task_crew(agent, task: Task) -> Crew:
    return Crew(agents=[agent], tasks=[task], process=Process.sequential, verbose=False)


__all__ = [
    "ApiEndpoint",
    "DesignOutput",
    "GeneratedTestsOutput",
    "ImplementationOutput",
    "RepairOutput",
    "RequirementsOutput",
    "ReviewFinding",
    "ReviewOutput",
    "SourceFile",
    "StageCrews",
    "StageTasks",
    "Task",
    "build_stage_crews",
    "build_stage_tasks",
]
