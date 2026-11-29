import json
from pathlib import Path

import pytest

from scripts.sdlc_chat_replay import (
    ChatItem,
    chat_html,
    load_replay,
    load_stage_specs,
    redact,
    resolve_stages,
)


def write_events(path: Path, events: list[dict]) -> Path:
    path.write_text(
        "".join(json.dumps(event) + "\n" for event in events), encoding="utf-8"
    )
    return path


def build_session(tmp_path: Path) -> Path:
    return write_events(
        tmp_path / "events.jsonl",
        [
            {
                "type": "session.start",
                "data": {
                    "sessionId": "abc123",
                    "startTime": "2026-11-29T09:00:00Z",
                    "context": {
                        "cwd": "/repo",
                        "repository": "jeff-gitcode/crewai-demo",
                        "branch": "feat",
                    },
                },
            },
            {
                "type": "user.message",
                "data": {"content": "injected memory", "source": "memory"},
            },
            {"type": "hook.start", "data": {}},
            {
                "type": "user.message",
                "data": {"content": "/jeff-sdlc-orchestrator-skill build it"},
            },
            {
                "type": "assistant.message",
                "data": {"content": "reading artifacts", "model": "m1"},
            },
            {
                "type": "tool.execution_start",
                "data": {
                    "toolCallId": "c1",
                    "toolName": "view",
                    "toolTitle": "Viewing file",
                    "arguments": "ghp_" + "a" * 24,
                },
            },
            {
                "type": "tool.execution_complete",
                "data": {"toolCallId": "c1", "result": "file body", "success": "true"},
            },
            {
                "type": "assistant.message",
                "data": {"content": "stage complete", "model": "m1"},
            },
        ],
    )


def test_load_replay_keeps_transcript_order_and_skips_memories(tmp_path: Path) -> None:
    replay = load_replay(build_session(tmp_path), None, 0, 10)

    assert replay.session_id == "abc123"
    assert replay.repository == "jeff-gitcode/crewai-demo"
    assert replay.total_events == 8
    assert [item.kind for item in replay.items] == [
        "user",
        "assistant",
        "tool",
        "tool_result",
        "assistant",
    ]
    assert replay.items[0].text == "/jeff-sdlc-orchestrator-skill build it"
    assert replay.items[1].meta == "m1"
    assert replay.items[3].success is True


def test_load_replay_redacts_secrets_in_tool_arguments(tmp_path: Path) -> None:
    replay = load_replay(build_session(tmp_path), None, 0, 10)

    tool_item = replay.items[2]
    assert "a" * 24 not in tool_item.text
    assert "gh*_<redacted>" in tool_item.text
    assert "gh*_<redacted>" in redact("token ghp_" + "b" * 24)


def test_load_replay_grep_starts_at_match_and_applies_limit(tmp_path: Path) -> None:
    replay = load_replay(build_session(tmp_path), "stage complete", 0, 1)

    assert [item.text for item in replay.items] == ["stage complete"]


def test_load_replay_rejects_unmatched_grep(tmp_path: Path) -> None:
    with pytest.raises(SystemExit, match="No chat item matches"):
        load_replay(build_session(tmp_path), "not-present", 0, 5)


def test_load_replay_window_keeps_only_the_selected_run(tmp_path: Path) -> None:
    path = write_events(
        tmp_path / "events.jsonl",
        [
            {
                "type": "user.message",
                "timestamp": "2026-11-28T06:40:00.000Z",
                "data": {"content": "earlier work"},
            },
            {
                "type": "user.message",
                "timestamp": "2026-11-28T06:55:14.892Z",
                "data": {"content": "/jeff-sdlc-orchestrator-skill create a todo api"},
            },
            {
                "type": "assistant.message",
                "timestamp": "2026-11-28T07:16:14.479Z",
                "data": {"content": "accept the POC", "model": "m1"},
            },
            {
                "type": "user.message",
                "timestamp": "2026-11-28T07:20:00.000Z",
                "data": {"content": "later work"},
            },
        ],
    )

    replay = load_replay(
        path,
        None,
        0,
        10,
        "2026-11-28T06:55:14Z",
        "2026-11-28T07:16:20Z",
    )

    assert [item.text for item in replay.items] == [
        "/jeff-sdlc-orchestrator-skill create a todo api",
        "accept the POC",
    ]


def test_load_replay_rejects_an_unparseable_window(tmp_path: Path) -> None:
    with pytest.raises(SystemExit, match="Unsupported --since"):
        load_replay(build_session(tmp_path), None, 0, 5, "yesterday")


def test_chat_html_survives_transcripts_that_contain_script_tags(
    tmp_path: Path,
) -> None:
    path = write_events(
        tmp_path / "events.jsonl",
        [
            {
                "type": "tool.execution_start",
                "data": {
                    "toolCallId": "c1",
                    "toolName": "view",
                    "arguments": {"path": "smoke.html"},
                },
            },
            {
                "type": "tool.execution_complete",
                "data": {
                    "toolCallId": "c1",
                    "success": True,
                    "result": "<script>alert(1)</script>",
                },
            },
        ],
    )

    html = chat_html(load_replay(path, None, 0, 5))

    assert html.count("</script>") == 1
    assert "<\\/script>" in html


def test_load_stages_maps_indexes_to_bands(tmp_path: Path) -> None:
    path = tmp_path / "stages.json"
    path.write_text(
        json.dumps([{"index": 3, "stage": "Plan", "detail": "slices"}]),
        encoding="utf-8",
    )
    items = load_replay(build_session(tmp_path), None, 0, 10).items

    assert resolve_stages(load_stage_specs(path), items) == {
        3: {"stage": "Plan", "detail": "slices"}
    }


def test_load_stages_rejects_an_entry_without_an_index(tmp_path: Path) -> None:
    path = tmp_path / "stages.json"
    path.write_text(json.dumps([{"stage": "Plan"}]), encoding="utf-8")

    with pytest.raises(SystemExit, match="non-negative integer index"):
        load_stage_specs(path)


def test_load_stage_specs_rejects_an_entry_without_a_stage(tmp_path: Path) -> None:
    path = tmp_path / "stages.json"
    path.write_text(json.dumps([{"index": 1}]), encoding="utf-8")

    with pytest.raises(SystemExit, match="non-empty stage"):
        load_stage_specs(path)


def test_load_stage_specs_rejects_index_and_match_together(tmp_path: Path) -> None:
    path = tmp_path / "stages.json"
    path.write_text(
        json.dumps([{"index": 1, "match": "plan", "stage": "Plan"}]),
        encoding="utf-8",
    )

    with pytest.raises(SystemExit, match="not both"):
        load_stage_specs(path)


def test_resolve_stages_anchors_a_stage_to_the_first_matching_item(
    tmp_path: Path,
) -> None:
    path = tmp_path / "stages.json"
    path.write_text(
        json.dumps(
            [
                {"match": r"file body", "stage": "Discover", "detail": "read the app"},
                {"index": 0, "stage": "Setup", "detail": "worktree"},
            ]
        ),
        encoding="utf-8",
    )
    items = load_replay(build_session(tmp_path), None, 0, 10).items

    stages = resolve_stages(load_stage_specs(path), items)

    assert stages[3] == {"stage": "Discover", "detail": "read the app"}
    assert stages[0] == {"stage": "Setup", "detail": "worktree"}


def test_resolve_stages_rejects_an_anchor_that_matches_nothing(tmp_path: Path) -> None:
    path = tmp_path / "stages.json"
    path.write_text(
        json.dumps([{"match": "notes-api-discovery.md", "stage": "Discover"}]),
        encoding="utf-8",
    )
    items = load_replay(build_session(tmp_path), None, 0, 10).items

    with pytest.raises(SystemExit, match="found nothing"):
        resolve_stages(load_stage_specs(path), items)


def test_resolve_stages_appends_end_entries_after_the_last_item(tmp_path: Path) -> None:
    path = tmp_path / "stages.json"
    path.write_text(
        json.dumps(
            [
                {"index": "end", "stage": "Deploy", "detail": "deferred"},
                {"index": "end", "stage": "Acceptance", "detail": "open"},
            ]
        ),
        encoding="utf-8",
    )
    items = load_replay(build_session(tmp_path), None, 0, 10).items

    stages = resolve_stages(load_stage_specs(path), items)

    assert list(stages) == [len(items), len(items) + 1]
    assert stages[len(items)]["stage"] == "Deploy"


def test_notes_runbook_replay_manifest_resolves_against_its_evidence() -> None:
    manifest = (
        Path(__file__).resolve().parents[1]
        / "docs"
        / "sdlc"
        / "notes-api-replay-stages.json"
    )
    specs = load_stage_specs(manifest)
    items = [
        ChatItem(kind="tool", text=spec["match"].replace("\\", ""))
        for spec in specs
        if spec["match"]
    ]

    stages = resolve_stages(specs, items)

    assert len(stages) == len(specs)
    assert sum(1 for spec in specs if spec["match"]) == len(items)
    assert stages[len(items)]["stage"].startswith("Deployment decision")


def test_chat_html_attaches_a_stage_band_to_its_item(tmp_path: Path) -> None:
    replay = load_replay(build_session(tmp_path), None, 0, 5)
    replay.stages = {0: {"stage": "Discover", "detail": "read the app"}}

    html = chat_html(replay)

    assert '"stage": {"stage": "Discover", "detail": "read the app"}' in html


def test_chat_html_appends_trailing_stages_as_chat_items(tmp_path: Path) -> None:
    replay = load_replay(build_session(tmp_path), None, 0, 5)
    end = len(replay.items)
    replay.stages = {
        end: {"stage": "Deploy", "detail": "deferred"},
        end + 1: {"stage": "Acceptance", "detail": "open"},
    }

    html = chat_html(replay)

    assert '"kind": "stage", "stage": {"stage": "Deploy", "detail": "deferred"}' in html
    assert '"kind": "stage", "stage": {"stage": "Acceptance", "detail": "open"}' in html
    assert html.index('"Deploy"') < html.index('"Acceptance"')
