"""CrewAI agent definitions for the five SDLC roles."""

from dataclasses import dataclass
from typing import Any

from crewai import Agent

PRODUCT_OWNER_ROLE = "Product Owner"
SOFTWARE_ARCHITECT_ROLE = "Software Architect"
BACKEND_DEVELOPER_ROLE = "Backend Developer"
QA_ENGINEER_ROLE = "QA Engineer"
CODE_REVIEWER_ROLE = "Code Reviewer"


@dataclass(frozen=True)
class AgentRoster:
    product_owner: Agent
    software_architect: Agent
    backend_developer: Agent
    qa_engineer: Agent
    code_reviewer: Agent

    def all(self) -> tuple[Agent, ...]:
        return (
            self.product_owner,
            self.software_architect,
            self.backend_developer,
            self.qa_engineer,
            self.code_reviewer,
        )


def _stage_agent(role: str, goal: str, backstory: str, llm: Any) -> Agent:
    return Agent(
        role=role,
        goal=goal,
        backstory=backstory,
        llm=llm,
        allow_delegation=False,
        verbose=False,
    )


def build_agents(llm: Any = None) -> AgentRoster:
    """Create the five stage agents; delegation is disabled for all of them."""
    return AgentRoster(
        product_owner=_stage_agent(
            PRODUCT_OWNER_ROLE,
            goal=(
                "Turn the project objective into complete, testable functional requirements "
                "and acceptance criteria."
            ),
            backstory=(
                "You are a pragmatic product owner who has shipped many small internal APIs. "
                "You write requirements that developers and testers can act on without "
                "guessing, and you never invent scope the objective does not ask for."
            ),
            llm=llm,
        ),
        software_architect=_stage_agent(
            SOFTWARE_ARCHITECT_ROLE,
            goal=(
                "Design a REST API architecture that satisfies every requirement, with explicit "
                "endpoints, data models, and error handling."
            ),
            backstory=(
                "You are a backend architect who favours simple, well-documented FastAPI "
                "services. You define contracts precisely, including status codes for every "
                "failure mode, so implementation has no open questions."
            ),
            llm=llm,
        ),
        backend_developer=_stage_agent(
            BACKEND_DEVELOPER_ROLE,
            goal=(
                "Implement the approved architecture as executable, lint-clean Python source "
                "files, and repair implementation defects from supplied evidence."
            ),
            backstory=(
                "You are a careful Python backend developer. You follow the approved design "
                "exactly, keep modules small, and when fixing a defect you address the root "
                "cause shown in the failure evidence rather than the symptom."
            ),
            llm=llm,
        ),
        qa_engineer=_stage_agent(
            QA_ENGINEER_ROLE,
            goal=(
                "Write pytest unit and integration tests that cover every acceptance "
                "criterion and exercise both success and error responses."
            ),
            backstory=(
                "You are a QA engineer focused on API contracts. You trace each acceptance "
                "criterion to at least one test and check invalid input and missing resources "
                "as carefully as the happy path."
            ),
            llm=llm,
        ),
        code_reviewer=_stage_agent(
            CODE_REVIEWER_ROLE,
            goal=(
                "Review the implementation and tests for quality, security, and "
                "maintainability, and flag every blocking issue."
            ),
            backstory=(
                "You are a senior reviewer who checks requirement coverage, input validation, "
                "error handling, and unsafe patterns. You report only evidenced findings and "
                "classify each as blocking, major, or minor."
            ),
            llm=llm,
        ),
    )
