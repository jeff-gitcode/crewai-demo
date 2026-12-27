import re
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


def _bullets(description: str) -> list[str]:
    """Return the stripped bullet rule lines of a task description."""
    return [line.strip() for line in description.splitlines() if line.strip().startswith("- ")]


def _numbered_rules(description: str) -> list[str]:
    """Return the stripped numbered rule lines of a task description."""
    return [
        line.strip()
        for line in description.splitlines()
        if re.match(r"^\d+\. ", line.strip())
    ]


def _lead_in(rule: str) -> str:
    """Return the first word of a numbered or bulleted rule as its imperative lead-in."""
    body = re.sub(r"^(?:\d+\. |-\s+)", "", rule)
    return body.split(" ", 1)[0].rstrip(",")


def test_implementation_prompt_has_one_authoritative_lint_rule_block(task_descriptions):
    implementation, _ = task_descriptions
    lines = implementation.splitlines()

    bullet_indices = [i for i, line in enumerate(lines) if line.strip().startswith("- ")]
    assert bullet_indices, "implementation prompt has no lint rule block"
    assert bullet_indices == list(range(bullet_indices[0], bullet_indices[-1] + 1)), (
        "implementation prompt must keep all lint rules in exactly one block"
    )
    assert implementation.count("lint-clean") == 1, "lint-cleanliness stated more than once"

    output_rule = "Return file paths and full contents only."
    assert lines.index(output_rule) < 5, "output constraint must stay near the top"
    assert lines.count(output_rule) == 1
    assert implementation.count("main.py") == 1
    assert implementation.count("ruff check --extend-ignore EXE002 .") == 1
    assert implementation.count("pytest -q") == 1

    rules = _bullets(implementation)
    assert len(rules) == 5, f"expected five lint rules, got {len(rules)}"
    assert all(_lead_in(rule) in {"Define", "Remove", "Use", "Prefer"} for rule in rules)

    for code, phrase, lead in (
        ("F821", "undefined", "Define"),
        ("F401", "unused imports", "Remove"),
        ("UP035", "collections.abc", "Use"),
        ("UP045", "X | None", "Use"),
    ):
        matching = [
            rule
            for rule in rules
            if code in rule and phrase in rule and _lead_in(rule) == lead
        ]
        assert len(matching) == 1, f"need one {lead} rule tying {code} to {phrase}"

    assert "FastAPI's RequestValidationError" in rules[1]
    assert "Pydantic's ValidationError" in rules[1]
    assert "ErrorResponse" in rules[1]
    assert "where your code references them" in rules[1]
    assert "self-contained" in rules[4]
    assert _lead_in(rules[4]) == "Prefer"


def test_repair_prompt_requires_fixing_all_ruff_findings_as_rules(task_descriptions):
    _, repair = task_descriptions
    numbered = _numbered_rules(repair)
    rules = _bullets(repair)

    bullet_indices = [
        i for i, line in enumerate(repair.splitlines()) if line.strip().startswith("- ")
    ]
    assert bullet_indices, "repair prompt has no Ruff rule block"
    assert bullet_indices == list(range(bullet_indices[0], bullet_indices[-1] + 1)), (
        "repair prompt must keep all Ruff rules in exactly one block"
    )

    for code, phrase in (
        ("F821", "undefined"),
        ("F401", "unused imports"),
        ("UP035", "collections.abc"),
        ("UP045", "X | None"),
    ):
        matching = [
            rule
            for rule in rules
            if code in rule and phrase in rule and _lead_in(rule) == "Fix"
        ]
        assert len(matching) == 1, f"need one imperative Fix rule for {code}: {phrase}"

    complete = [
        rule for rule in numbered if "complete corrected" in rule and _lead_in(rule) == "Return"
    ]
    assert len(complete) == 1

    weaken = [rule for rule in numbered if "weaken" in rule]
    assert len(weaken) == 1 and _lead_in(weaken[0]) == "Do"
