"""Contract tests for the SDLC orchestrator skill and the checkpoints it produces."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / ".github" / "skills" / "jeff-sdlc-orchestrator-skill"
SKILL = SKILL_DIR / "SKILL.md"
EVALS = SKILL_DIR / "evals" / "evals.json"
CHECKPOINT_DIR = ROOT / "docs" / "sdlc"
DECISION_FIELDS = ("Backlog decision:", "Deployment decision:")
EVAL_KEYS = {"id", "prompt", "expected_output"}


def load_evals() -> list[dict]:
    return json.loads(EVALS.read_text(encoding="utf-8"))["evals"]


def load_skill() -> str:
    return SKILL.read_text(encoding="utf-8")


def checkpoint_template() -> str:
    skill = load_skill()
    start = skill.index("```markdown", skill.index("## Resume and checkpoint format"))
    return skill[start : skill.index("```", start + 3)]


def run_checkpoints() -> list[Path]:
    return sorted(
        path
        for path in CHECKPOINT_DIR.glob("*.md")
        if "Current stage:" in path.read_text(encoding="utf-8")
    )


def test_evals_have_unique_sequential_ids() -> None:
    ids = [case["id"] for case in load_evals()]

    assert ids == list(range(1, len(ids) + 1))


def test_evals_have_complete_cases() -> None:
    for case in load_evals():
        assert set(case) == EVAL_KEYS
        assert isinstance(case["id"], int)
        assert case["prompt"].strip()
        assert case["expected_output"].strip()


def test_skill_requires_a_recorded_backlog_decision() -> None:
    skill = " ".join(load_skill().split())

    assert "Backlog decision: deferred" in skill
    assert "re-entry condition" in skill
    assert "do not create an issue, project item, or label to close the gap" in skill


def test_skill_requires_a_recorded_deployment_disposition() -> None:
    skill = " ".join(load_skill().split())

    for disposition in ("deployed —", "prepared, not applied", "deferred —"):
        assert f"Deployment decision: {disposition}" in skill
    assert "deployment disposition is unrecorded is not complete" in skill


def test_checkpoint_template_carries_both_decisions() -> None:
    template = checkpoint_template()

    for field in DECISION_FIELDS:
        assert field in template


def test_run_checkpoints_record_both_decisions() -> None:
    checkpoints = run_checkpoints()

    assert checkpoints, "expected at least one run checkpoint under docs/sdlc"

    for checkpoint in checkpoints:
        lines = checkpoint.read_text(encoding="utf-8").splitlines()
        for field in DECISION_FIELDS:
            line = next((line for line in lines if line.startswith(field)), None)
            assert line, f"{checkpoint.name} is missing {field}"

            value = line.removeprefix(field).strip()
            assert value, f"{checkpoint.name} has an empty {field}"

            if "deferred" in value:
                assert "revisit" in value, (
                    f"{checkpoint.name} defers without a re-entry condition: {line}"
                )
