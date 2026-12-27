"""FastAPI project profile: prompts, design validation, checks, and readiness probe."""

from pathlib import Path

from crewai_sdlc_poc import tasks as task_module
from crewai_sdlc_poc.agents import AgentRoster
from crewai_sdlc_poc.tasks import (
    DesignOutput,
    GeneratedTestsOutput,
    ImplementationOutput,
    RepairOutput,
    RequirementsOutput,
    ReviewOutput,
    StageTasks,
)
from crewai_sdlc_poc.tools.command_tools import DEFAULT_ALLOWED_COMMANDS
from crewai_sdlc_poc.tools.file_tools import write_text

APP_DIRECTORY = "app"

_SYNTAX_CHECK = ("syntax", ["python", "-m", "compileall", "-q", "."], 120.0)
_VALIDATION_CHECKS = (
    _SYNTAX_CHECK,
    ("lint", ["ruff", "check", "--extend-ignore", "EXE002", "."], 120.0),
    ("tests", ["pytest", "-q"], 300.0),
)
READINESS_TEST_FILE = "test_readiness.py"
_READINESS_CHECK = ("readiness", ["pytest", "-q", READINESS_TEST_FILE], 120.0)
# Orchestrator-owned probe: readiness means the generated app imports and serves its
# OpenAPI document through the ASGI stack. It is fixed text, never LLM output.
_READINESS_PROBE = """from fastapi.testclient import TestClient


def test_application_is_ready():
    from main import app

    with TestClient(app) as client:
        response = client.get("/openapi.json")
    assert response.status_code == 200
"""

def validate_design(output: DesignOutput) -> list[str]:
    problems = []
    for endpoint in output.endpoints:
        label = f"{endpoint.method} {endpoint.path}"
        if "{" in endpoint.path and 404 not in endpoint.error_statuses:
            problems.append(f"{label} takes an identifier but does not declare 404")
        if endpoint.method.upper() in {"POST", "PUT"} and 422 not in endpoint.error_statuses:
            problems.append(f"{label} accepts a body but does not declare 422")
        if not 200 <= endpoint.success_status < 300:
            problems.append(f"{label} declares non-success status {endpoint.success_status}")
    return problems


def build_tasks(agents: AgentRoster) -> StageTasks:
    """Create the six stage tasks with explicit upstream context dependencies."""
    requirements = task_module.Task(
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
    design = task_module.Task(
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
    implementation = task_module.Task(
        description=(
            "Implement the approved requirements and design as a FastAPI application.\n"
            "Return file paths and full contents only.\n"
            "Objective: {objective}\n"
            "Approved requirements:\n{requirements}\n"
            "Approved design:\n{design}\n"
            "1. Follow the endpoint contracts and data models exactly.\n"
            "2. Produce complete, executable Python source files, with the FastAPI app object "
            "named `app` in main.py at the workspace root.\n"
            "3. Apply these lint rules to every file so the code is lint-clean on the first "
            "attempt:\n"
            "   - Define or import every referenced name in the same file or from an installed "
            "library or another returned file; never leave a name undefined (Ruff F821).\n"
            "   - Define or import the response models you use in FastAPI responses= arguments "
            "and exception handlers before use, including your own ErrorResponse and, where your "
            "code references them, FastAPI's RequestValidationError and Pydantic's "
            "ValidationError.\n"
            "   - Remove unused imports; keep only imports used in the file (Ruff F401).\n"
            "   - Use Python 3.10+ annotations: X | None instead of Optional[X], and import "
            "Callable, Iterable, and other ABCs from collections.abc instead of typing "
            "(Ruff UP035, UP045).\n"
            "   - Prefer a small number of self-contained modules and keep imports consistent "
            "across any returned files.\n"
            "4. The finished app must pass `ruff check --extend-ignore EXE002 .` and `pytest -q`.\n"
        ),
        expected_output="Implementation summary and complete source files.",
        agent=agents.backend_developer,
        output_pydantic=ImplementationOutput,
    )
    qa = task_module.Task(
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
    repair = task_module.Task(
        description=(
            "Repair the implementation using the failure evidence below.\n"
            "Approved requirements:\n{requirements}\n"
            "Approved design:\n{design}\n"
            "Current implementation files:\n{implementation}\n"
            "Failure evidence: {failure_evidence}\n"
            "1. Identify the root cause shown by the evidence.\n"
            "2. Fix ALL Ruff findings in the supplied evidence, each as a required rule:\n"
            "   - Fix F821 undefined names by defining or importing every referenced name.\n"
            "   - Fix F401 unused imports by removing imports not used in the file.\n"
            "   - Fix UP035 and UP045 typing rules: import Callable and Iterable from "
            "collections.abc, and write X | None instead of Optional[X].\n"
            "3. Return complete corrected file contents with every referenced name defined or "
            "imported.\n"
            "4. Do not delete tests or weaken behavior to make the checks pass.\n"
            "Return corrected full file contents for every file that must change."
        ),
        expected_output="Root cause and corrected full source files.",
        agent=agents.backend_developer,
        output_pydantic=RepairOutput,
    )
    review = task_module.Task(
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



def write_readiness_probe(app_directory: Path) -> Path:
    """Write the fixed readiness probe into the generated app directory."""
    return write_text(app_directory, READINESS_TEST_FILE, _READINESS_PROBE)


class FastAPIProfile:
    """Default profile for a generated FastAPI service."""

    name = "fastapi"
    app_directory = APP_DIRECTORY

    def build_tasks(self, agents: AgentRoster) -> StageTasks:
        return build_tasks(agents)

    def validate_design(self, output: DesignOutput) -> list[str]:
        return validate_design(output)

    def validation_checks(self):
        return (*_VALIDATION_CHECKS, _READINESS_CHECK)

    def allowed_commands(self) -> tuple[str, ...]:
        return tuple(DEFAULT_ALLOWED_COMMANDS)

    def write_readiness_probe(self, app_directory: Path) -> Path:
        return write_readiness_probe(app_directory)


FASTAPI_PROFILE = FastAPIProfile()
