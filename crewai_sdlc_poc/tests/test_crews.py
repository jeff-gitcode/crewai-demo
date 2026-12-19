from types import SimpleNamespace

import pytest
from crewai import Crew
from crewai.utilities.string_utils import interpolate_only

from crewai_sdlc_poc.agents import build_agents
from crewai_sdlc_poc.crews.sdlc_crews import CrewStageRunner
from crewai_sdlc_poc.tasks import RepairOutput, ReviewOutput, SourceFile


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
