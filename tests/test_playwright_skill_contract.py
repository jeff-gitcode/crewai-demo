"""Contract tests for the Playwright E2E skill and its eval cases."""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / ".github" / "skills" / "jeff-playwright-e2e-skill"
SKILL = SKILL_DIR / "SKILL.md"
EVALS = SKILL_DIR / "evals" / "evals.json"
EVAL_KEYS = {"id", "prompt", "expected_output", "files", "assertions"}


def load_skill() -> str:
    return SKILL.read_text(encoding="utf-8")


def load_evals() -> list[dict]:
    return json.loads(EVALS.read_text(encoding="utf-8"))["evals"]


def flattened_skill() -> str:
    return " ".join(load_skill().split())


def test_skill_directory_matches_its_front_matter() -> None:
    skill = load_skill()
    name = re.search(r"^name: (.+)$", skill, re.MULTILINE).group(1).strip()
    description = re.search(r"^description: (.+)$", skill, re.MULTILINE).group(1)

    assert name == SKILL_DIR.name
    assert 0 < len(description) <= 1024


def test_evals_have_unique_sequential_ids_and_complete_cases() -> None:
    evals = load_evals()

    assert [case["id"] for case in evals] == list(range(1, len(evals) + 1))
    for case in evals:
        assert set(case) == EVAL_KEYS
        assert case["prompt"].strip()
        assert case["expected_output"].strip()
        assert case["assertions"]
        assert all(assertion.strip() for assertion in case["assertions"])


def test_skill_requires_the_cheapest_observable_layer() -> None:
    skill = flattened_skill()

    assert "Pick the cheapest layer that can observe the claim" in skill
    assert "API test with status and body" in skill
    assert "does not belong in a browser test yet" in skill


def test_skill_treats_embedded_payloads_as_hostile() -> None:
    skill = flattened_skill()

    assert "escape `</` as `<\\/`" in skill
    assert "count `</script>` occurrences" in skill
    assert "Redact secrets before rendering" in skill


def test_skill_requires_anchored_narration_that_fails_loudly() -> None:
    skill = flattened_skill()

    assert "Fail the build when an anchor finds nothing" in skill
    assert "never delete narration to make the replay pass" in skill
    assert "never narrate unrecorded work" in skill.lower()


def test_skill_requires_media_verification_beyond_file_existence() -> None:
    skill = flattened_skill()

    assert "A non-zero file proves nothing" in skill
    assert "sample frames early, middle, and late" in skill
    assert "Verify with counts" in skill
