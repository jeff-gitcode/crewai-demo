"""Contract tests tying the Notes runbook, its replay harness, and its manifest.

The runbook is only replay-capable while three artifacts agree: the card names
the live harness emits, the stage table the runbook documents, and the anchors
in the transcript chat replay manifest. Each test below fails on drift instead
of letting a replay narrate a stage the run never produced.
"""

import ast
import json
import re
from pathlib import Path

from scripts.sdlc_chat_replay import load_replay, load_stage_specs, resolve_stages

ROOT = Path(__file__).resolve().parents[1]
RUNBOOK = ROOT / "docs" / "sdlc" / "notes-api-runbook.md"
MANIFEST = ROOT / "docs" / "sdlc" / "notes-api-replay-stages.json"
HARNESS = ROOT / "scripts" / "playwright_notes_runbook.py"
TRANSCRIPT = ROOT / "tests" / "fixtures" / "notes-api-sdlc-events.jsonl"


def runbook_text() -> str:
    return RUNBOOK.read_text(encoding="utf-8")


def replay_section() -> str:
    text = runbook_text()
    return text[text.index("## Replay capture") : text.index("## Lifecycle")]


def documented_live_cards() -> list[str]:
    for block in re.findall(r"```text\n(.*?)```", replay_section(), re.DOTALL):
        lines = [line.strip() for line in block.splitlines() if line.strip()]
        if "Replay complete" in lines:
            return lines
    raise AssertionError("Runbook is missing the live replay card list")


def harness_live_cards() -> set[str]:
    """Collect the stage names the harness actually passes to progress()."""
    tree = ast.parse(HARNESS.read_text(encoding="utf-8"))
    cards: set[str] = set()
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "progress"
            and node.args
            and isinstance(node.args[0], ast.Constant)
            and isinstance(node.args[0].value, str)
        ):
            cards.add(node.args[0].value)
        if not isinstance(node, ast.Assign) or len(node.targets) != 1:
            continue
        target, value = node.targets[0], node.value
        if not isinstance(target, ast.Name):
            continue
        if target.id == "sdlc_stages" and isinstance(value, ast.List):
            cards.update(
                element.elts[0].value
                for element in value.elts
                if isinstance(element, ast.Tuple)
                and element.elts
                and isinstance(element.elts[0], ast.Constant)
                and isinstance(element.elts[0].value, str)
            )
        if target.id == "commands" and isinstance(value, ast.Dict):
            cards.update(
                key.value
                for key in value.keys
                if isinstance(key, ast.Constant) and isinstance(key.value, str)
            )
    return cards


def runbook_stage_table() -> list[tuple[str, str]]:
    """Read the stage table, ignoring any other table in the same section."""
    lines = replay_section().splitlines()
    start = next(
        index
        for index, line in enumerate(lines)
        if line.startswith("| Runbook section")
    )
    rows: list[tuple[str, str]] = []
    for line in lines[start + 1 :]:
        if not line.startswith("|"):
            break
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) != 3 or cells[0] == "---":
            continue
        rows.append((cells[1].strip("`"), cells[2]))
    return rows


def manifest() -> list[dict]:
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def unescape(pattern: str) -> str:
    return pattern.replace("\\", "")


def test_runbook_documents_exactly_the_cards_the_harness_emits() -> None:
    documented = documented_live_cards()

    assert len(documented) == len(set(documented)), "duplicate card names documented"
    assert set(documented) == harness_live_cards()


def test_every_runbook_stage_exists_in_the_manifest() -> None:
    names = {entry["stage"] for entry in manifest()}

    missing = [stage for stage, _ in runbook_stage_table() if stage not in names]

    assert missing == []


def test_every_stage_label_in_the_manifest_is_documented() -> None:
    documented = {stage for stage, _ in runbook_stage_table()}
    staged = {entry["stage"] for entry in manifest() if "Stage " in entry["stage"]}

    assert staged <= documented


def test_manifest_anchors_are_the_evidence_its_own_stage_row_names() -> None:
    evidence = {stage: cell.replace("`", "") for stage, cell in runbook_stage_table()}

    missing = [
        entry["match"]
        for entry in manifest()
        if entry.get("match")
        and unescape(entry["match"]) not in evidence.get(entry["stage"], "")
    ]

    assert missing == []


def test_manifest_trailing_entries_come_last_and_are_tagged() -> None:
    entries = manifest()
    offsets = [
        index for index, entry in enumerate(entries) if entry.get("index") == "end"
    ]

    assert offsets == list(range(len(entries) - len(offsets), len(entries)))
    assert {entries[index]["stage"] for index in offsets} == {
        "Deployment decision · deferred",
        "Acceptance",
        "Closeout",
    }


def test_manifest_resolves_in_run_order_against_the_recorded_transcript() -> None:
    items = load_replay(TRANSCRIPT, None, 0, 10**9).items
    stages = resolve_stages(load_stage_specs(MANIFEST), items)

    assert [stages[index]["stage"] for index in sorted(stages)] == [
        entry["stage"] for entry in manifest()
    ]
    stamps = [items[index].timestamp for index in sorted(stages) if index < len(items)]
    assert stamps == sorted(stamps)
