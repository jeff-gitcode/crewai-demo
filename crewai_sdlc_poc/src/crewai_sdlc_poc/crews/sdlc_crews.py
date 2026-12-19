"""CrewAI stage runner that executes each SDLC stage crew with explicit upstream content.

Every stage receives the artifact text it depends on as kickoff inputs. CrewAI ``context``
alone is not relied on, because each stage runs in its own crew.
"""

from typing import Any, Protocol, TypeVar

from crewai import Crew, Process
from pydantic import BaseModel

from crewai_sdlc_poc.agents import AgentRoster, build_agents
from crewai_sdlc_poc.tasks import (
    DesignOutput,
    GeneratedTestsOutput,
    ImplementationOutput,
    RepairOutput,
    RequirementsOutput,
    ReviewOutput,
    build_stage_crews,
    build_stage_tasks,
)

OutputT = TypeVar("OutputT", bound=BaseModel)


class StageOutputError(RuntimeError):
    """Raised when a stage crew finishes without its structured output."""


class StageRunner(Protocol):
    def requirements(self, objective: str) -> RequirementsOutput: ...

    def design(self, objective: str, requirements: str) -> DesignOutput: ...

    def implementation(
        self, objective: str, requirements: str, design: str
    ) -> ImplementationOutput: ...

    def tests(
        self, objective: str, requirements: str, design: str, implementation: str
    ) -> GeneratedTestsOutput: ...

    def repair(
        self,
        objective: str,
        requirements: str,
        design: str,
        implementation: str,
        failure_evidence: str,
    ) -> RepairOutput: ...

    def review(
        self, requirements: str, design: str, implementation: str, tests: str
    ) -> ReviewOutput: ...


class CrewStageRunner:
    """Runs the five SDLC stage crews through CrewAI; repair uses a Developer-only crew."""

    def __init__(self, llm: Any = None, agents: AgentRoster | None = None) -> None:
        self._agents = agents or build_agents(llm)
        self._tasks = build_stage_tasks(self._agents)
        self._crews = build_stage_crews(self._agents, self._tasks)
        self._repair_crew = Crew(
            agents=[self._agents.backend_developer],
            tasks=[self._tasks.repair],
            process=Process.sequential,
            verbose=False,
        )

    def requirements(self, objective: str) -> RequirementsOutput:
        return _kickoff(self._crews.requirements, RequirementsOutput, objective=objective)

    def design(self, objective: str, requirements: str) -> DesignOutput:
        return _kickoff(self._crews.architecture, DesignOutput, requirements=requirements)

    def implementation(
        self, objective: str, requirements: str, design: str
    ) -> ImplementationOutput:
        return _kickoff(
            self._crews.implementation,
            ImplementationOutput,
            objective=objective,
            requirements=requirements,
            design=design,
        )

    def tests(
        self, objective: str, requirements: str, design: str, implementation: str
    ) -> GeneratedTestsOutput:
        return _kickoff(
            self._crews.qa,
            GeneratedTestsOutput,
            requirements=requirements,
            design=design,
            implementation=implementation,
        )

    def repair(
        self,
        objective: str,
        requirements: str,
        design: str,
        implementation: str,
        failure_evidence: str,
    ) -> RepairOutput:
        return _kickoff(
            self._repair_crew,
            RepairOutput,
            requirements=requirements,
            design=design,
            implementation=implementation,
            failure_evidence=failure_evidence,
        )

    def review(
        self, requirements: str, design: str, implementation: str, tests: str
    ) -> ReviewOutput:
        return _kickoff(
            self._crews.review,
            ReviewOutput,
            requirements=requirements,
            design=design,
            implementation=implementation,
            tests=tests,
        )


def _kickoff(crew: Crew, output_model: type[OutputT], **inputs: str) -> OutputT:
    result = crew.kickoff(inputs=inputs)
    output = getattr(result, "pydantic", None)
    if not isinstance(output, output_model):
        raise StageOutputError(f"stage returned no {output_model.__name__} output")
    return output
