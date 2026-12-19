from types import SimpleNamespace
from unittest.mock import patch

import pytest

from crewai_sdlc_poc.agents import AgentRoster, build_agents
from crewai_sdlc_poc.tasks import (
    ReviewFinding,
    ReviewOutput,
    StageTasks,
    build_stage_crews,
    build_stage_tasks,
)

ROLES = [
    "Product Owner",
    "Software Architect",
    "Backend Developer",
    "QA Engineer",
    "Code Reviewer",
]


@pytest.fixture
def roster() -> AgentRoster:
    return build_agents(llm="gpt-4o-mini")


@pytest.fixture
def mocked_tasks(roster: AgentRoster):
    with patch(
        "crewai_sdlc_poc.tasks.Task",
        side_effect=lambda **kwargs: SimpleNamespace(**kwargs),
    ):
        return build_stage_tasks(roster)


def test_roster_has_exactly_five_distinct_roles(roster: AgentRoster):
    agents = roster.all()

    assert len(agents) == 5
    assert [agent.role for agent in agents] == ROLES


def test_agents_have_goal_backstory_and_no_delegation(roster: AgentRoster):
    for agent in roster.all():
        assert agent.goal.strip()
        assert agent.backstory.strip()
        assert agent.allow_delegation is False


def test_stage_tasks_are_assigned_to_matching_agents(roster: AgentRoster, mocked_tasks: StageTasks):
    assert mocked_tasks.requirements.agent is roster.product_owner
    assert mocked_tasks.design.agent is roster.software_architect
    assert mocked_tasks.implementation.agent is roster.backend_developer
    assert mocked_tasks.qa.agent is roster.qa_engineer
    assert mocked_tasks.repair.agent is roster.backend_developer
    assert mocked_tasks.review.agent is roster.code_reviewer


def test_stage_task_context_declares_dependencies(mocked_tasks: StageTasks):
    t = mocked_tasks

    assert getattr(t.requirements, "context", None) is None
    assert t.design.context == [t.requirements]
    assert t.implementation.context == [t.requirements, t.design]
    assert t.qa.context == [t.requirements, t.design, t.implementation]
    assert t.repair.context == [t.implementation, t.qa]
    assert t.review.context == [t.requirements, t.design, t.implementation, t.qa]


def test_stage_crews_hold_one_stage_agent_each(roster: AgentRoster, mocked_tasks: StageTasks):
    crews_created = []

    def fake_crew(**kwargs):
        crew = SimpleNamespace(**kwargs)
        crews_created.append(crew)
        return crew

    with patch("crewai_sdlc_poc.tasks.Crew", side_effect=fake_crew):
        crews = build_stage_crews(roster, mocked_tasks)

    assert len(crews_created) == 5
    assert crews.requirements.tasks == [mocked_tasks.requirements]
    assert crews.architecture.agents == [roster.software_architect]
    assert crews.implementation.tasks == [mocked_tasks.implementation]
    assert crews.qa.agents == [roster.qa_engineer]
    assert crews.review.tasks == [mocked_tasks.review]


def test_real_crewai_objects_accept_stage_configuration(roster: AgentRoster):
    tasks = build_stage_tasks(roster)
    crews = build_stage_crews(roster, tasks)

    assert tasks.design.context == [tasks.requirements]
    assert crews.review.agents == [roster.code_reviewer]
    assert [agent.role for agent in roster.all()] == ROLES


def test_review_blocks_only_on_blocking_findings():
    blocking = ReviewOutput(
        summary="Unsafe deletion path",
        findings=[
            ReviewFinding(severity="minor", location="app.py", description="naming"),
            ReviewFinding(severity="blocking", location="app.py", description="no 404"),
        ],
    )
    advisory = ReviewOutput(
        summary="Minor only",
        findings=[ReviewFinding(severity="major", location="app.py", description="docs")],
    )

    assert blocking.has_blocking_findings is True
    assert advisory.has_blocking_findings is False
