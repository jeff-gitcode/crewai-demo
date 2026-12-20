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
    """Create the six stage tasks with explicit upstream context dependencies."""
    requirements = Task(
        description=(
            "Analyse the project objective: {objective}\n"
            "1. Produce a concise summary of the objective.\n"
            "2. List every functional requirement needed to meet it.\n"
            "3. Define testable acceptance criteria for each requirement.\n"
            "Do not add scope beyond the objective."
        ),
        expected_output="Requirements with summary, functional requirements, and acceptance criteria.",
        agent=agents.product_owner,
        output_pydantic=RequirementsOutput,
    )
    design = Task(
        description=(
            "Using the approved requirements, design the application architecture.\n"
            "Approved requirements:\n{requirements}\n"
            "1. Define every REST endpoint with method, path, success status, and error statuses.\n"
            "2. Define the data models.\n"
            "3. Specify error handling, including 404 for unknown resources and 422 for "
            "invalid input.\n"
            "4. Confirm each acceptance criterion maps to the design."
        ),
        expected_output="Design with summary, endpoint contracts, data models, and error handling.",
        agent=agents.software_architect,
        output_pydantic=DesignOutput,
    )
    implementation = Task(
        description=(
            "Implement the approved requirements and design as a FastAPI application.\n"
            "Objective: {objective}\n"
            "Approved requirements:\n{requirements}\n"
            "Approved design:\n{design}\n"
            "1. Follow the endpoint contracts and data models exactly.\n"
            "2. Produce complete, executable Python source files.\n"
            "3. Keep every file syntactically valid and lint-clean so it passes Ruff.\n"
            "4. Place the FastAPI application object named `app` in main.py at the workspace root.\n"
            "5. Follow these coding rules in every file so the code is lint-clean on first pass:\n"
            "   - Every name referenced in a file must be defined in that file or imported from "
            "an installed library or another returned file; never reference undefined symbols "
            "(Ruff F821).\n"
            "   - Define or import all Pydantic error and response models before use, including "
            "ErrorResponse, RequestValidationError, and ValidationError, wherever they appear in "
            "FastAPI responses= model arguments or custom exception handlers.\n"
            "   - Do not include unused imports; remove any import not used in the file "
            "(Ruff F401).\n"
            "   - Use Python 3.10+ annotations: X | None instead of Optional[X], and import "
            "Callable, Iterable, and other ABCs from collections.abc, not typing "
            "(Ruff UP035 and UP045).\n"
            "   - Prefer a small number of self-contained modules; if multiple files are "
            "returned, make their imports consistent across files.\n"
            "6. The finished app must expose `app` in main.py and pass "
            "`ruff check --extend-ignore EXE002 .` and `pytest -q`.\n"
            "Return file paths and full contents only."
        ),
        expected_output="Implementation summary and complete source files.",
        agent=agents.backend_developer,
        output_pydantic=ImplementationOutput,
    )
    qa = Task(
        description=(
            "Write pytest tests for the implemented API.\n"
            "Approved requirements:\n{requirements}\n"
            "Approved design:\n{design}\n"
            "Implementation files:\n{implementation}\n"
            "1. Cover every acceptance criterion with at least one test.\n"
            "2. Test success responses, 404 for unknown IDs, and 422 for invalid models.\n"
            "3. Report which acceptance criteria the tests cover.\n"
            "Return file paths and full contents only."
        ),
        expected_output="Pytest test files and the list of covered acceptance criteria.",
        agent=agents.qa_engineer,
        output_pydantic=GeneratedTestsOutput,
    )
    repair = Task(
        description=(
            "Repair the implementation using the failure evidence below.\n"
            "Approved requirements:\n{requirements}\n"
            "Approved design:\n{design}\n"
            "Current implementation files:\n{implementation}\n"
            "Failure evidence: {failure_evidence}\n"
            "1. Identify the root cause shown by the evidence.\n"
            "2. Fix ALL Ruff findings in the supplied evidence, including F821 undefined names, "
            "F401 unused imports, and the UP035 and UP045 typing rules: import Callable and "
            "Iterable from collections.abc, and write X | None instead of Optional[X].\n"
            "3. Return complete corrected file contents with every referenced name defined or "
            "imported; never leave an undefined name behind.\n"
            "4. Do not delete tests or weaken behavior to make the checks pass.\n"
            "Return corrected full file contents for every file that must change."
        ),
        expected_output="Root cause and corrected full source files.",
        agent=agents.backend_developer,
        output_pydantic=RepairOutput,
    )
    review = Task(
        description=(
            "Review the implementation and tests against the requirements and design.\n"
            "Approved requirements:\n{requirements}\n"
            "Approved design:\n{design}\n"
            "Implementation files:\n{implementation}\n"
            "Test files:\n{tests}\n"
            "1. Check code quality, security, and maintainability.\n"
            "2. Check that every acceptance criterion is covered by tests.\n"
            "3. Classify each finding as blocking, major, or minor with a location.\n"
            "Report only issues supported by the supplied artifacts."
        ),
        expected_output="Review summary and classified findings.",
        agent=agents.code_reviewer,
        output_pydantic=ReviewOutput,
    )
    return StageTasks(
        requirements=requirements,
        design=design,
        implementation=implementation,
        qa=qa,
        repair=repair,
        review=review,
    )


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
