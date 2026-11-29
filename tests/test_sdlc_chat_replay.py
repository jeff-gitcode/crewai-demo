import json
from pathlib import Path

import pytest

from scripts.sdlc_chat_replay import load_replay, redact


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
