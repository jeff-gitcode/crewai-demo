from types import SimpleNamespace
from unittest.mock import patch

import pytest
from crewai import Crew
from crewai.utilities.string_utils import interpolate_only

from crewai_sdlc_poc.agents import build_agents
from crewai_sdlc_poc.crews.sdlc_crews import CrewStageRunner
from crewai_sdlc_poc.tasks import (
    RepairOutput,
    ReviewOutput,
    SourceFile,
    build_stage_tasks,
)


@pytest.fixture
def kickoffs(monkeypatch):
    """Record each kickoff's interpolated task description and reject reused task state."""
    recorded: list[str] = []

    def fake_kickoff(self, inputs=None, **_):
        task = self.tasks[0]
        assert task.output is None, "a kickoff must not see a previous task output"
        assert not isinstance(task.context, list), "stage tasks must not reuse CrewAI context"
        recorded.append(interpolate_only(task.description, inputs or {}))
        if task.output_pydantic is RepairOutput:
            pydantic = RepairOutput(
                root_cause="fixed", files=[SourceFile(path="main.py", content="app = 1\n")]
            )
        else:
            pydantic = ReviewOutput(summary="clean")
        return SimpleNamespace(pydantic=pydantic)

    monkeypatch.setattr(Crew, "kickoff", fake_kickoff)
    return recorded


def test_repeated_repair_and_review_kickoffs_receive_fresh_upstream_content(kickoffs):
    runner = CrewStageRunner(agents=build_agents(None))

    runner.review(requirements="REQ", design="DES", implementation="IMPL-v1", tests="TESTS")
    runner.review(requirements="REQ", design="DES", implementation="IMPL-v2", tests="TESTS")
    runner.repair(
        objective="build",
        requirements="REQ",
        design="DES",
        implementation="IMPL-v2",
        failure_evidence="EVIDENCE-v1",
    )
    runner.repair(
        objective="build",
        requirements="REQ",
        design="DES",
        implementation="IMPL-v3",
        failure_evidence="EVIDENCE-v2",
    )

    first_review, second_review, first_repair, second_repair = kickoffs
    assert "IMPL-v1" in first_review and "IMPL-v2" not in first_review
    assert "IMPL-v2" in second_review and "IMPL-v1" not in second_review
    assert "EVIDENCE-v1" in first_repair and "EVIDENCE-v2" not in first_repair
    assert "IMPL-v3" in second_repair and "IMPL-v2" not in second_repair
    assert "EVIDENCE-v2" in second_repair and "EVIDENCE-v1" not in second_repair


@pytest.fixture
def task_descriptions() -> tuple[str, str]:
    """Return the raw implementation and repair task descriptions."""
    with patch(
        "crewai_sdlc_poc.tasks.Task",
        side_effect=lambda **kwargs: SimpleNamespace(**kwargs),
    ):
        tasks = build_stage_tasks(build_agents(None))
    return tasks.implementation.description, tasks.repair.description


def test_implementation_prompt_requires_lint_clean_code(task_descriptions):
    implementation, _ = task_descriptions

    for guidance in (
        "undefined",
        "ErrorResponse",
        "RequestValidationError",
        "ValidationError",
        "unused imports",
        "collections.abc",
        "X | None",
        "self-contained",
        "ruff check --extend-ignore EXE002 .",
        "pytest -q",
    ):
        assert guidance in implementation, f"implementation prompt missing: {guidance}"


def test_repair_prompt_requires_fixing_all_ruff_findings(task_descriptions):
    _, repair = task_descriptions

    for guidance in (
        "F821",
        "F401",
        "UP035",
        "UP045",
        "undefined",
        "unused imports",
        "collections.abc",
        "X | None",
        "complete corrected",
        "weaken",
    ):
        assert guidance in repair, f"repair prompt missing: {guidance}"
