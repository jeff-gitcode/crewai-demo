"""End-to-end test for the Notes API SDLC chat replay.

This drives the replay the way the runbook does: a transcript plus the manifest
of stage anchors goes into ``scripts/sdlc_chat_replay.py``, which writes the
chat HTML, a screenshot, and a video. The rendered page is then opened in a real
browser to prove the demo a viewer sees - stage bands in run order, tool cards,
escaped payloads, and trailing decisions - actually arrives from that pipeline.
"""

import json
import subprocess
import sys
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

ROOT = Path(__file__).resolve().parents[1]
REPLAY = ROOT / "scripts" / "sdlc_chat_replay.py"
MANIFEST = ROOT / "docs" / "sdlc" / "notes-api-replay-stages.json"
XSS_PAYLOAD = '<script>alert("xss")</script> <img src=x onerror=alert(1)>'


def manifest() -> list[dict]:
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def unescape(pattern: str) -> str:
    return pattern.replace("\\", "")


def expected_stages() -> list[str]:
    """Run order: anchored stages first, then the manifest's trailing decisions."""
    entries = manifest()
    anchored = [entry["stage"] for entry in entries if entry.get("match")]
    trailing = [entry["stage"] for entry in entries if entry.get("index") == "end"]
    return anchored + trailing


def write_session(path: Path) -> Path:
    events: list[dict] = [
        {
            "type": "session.start",
            "data": {
                "sessionId": "notes-api-sdlc-e2e",
                "startTime": "2026-11-29T09:00:00Z",
                "context": {
                    "cwd": "/tmp/notes-api-sdlc",
                    "repository": "jeff-gitcode/crewai-demo",
                    "branch": "feat/notes-api",
                },
            },
        },
        {
            "type": "user.message",
            "data": {"content": "Run the SDLC for Notes API from discovery to review."},
        },
    ]
    for index, entry in enumerate(entry for entry in manifest() if entry.get("match")):
        evidence = unescape(entry["match"])
        call_id = f"call-{index}"
        events.append(
            {
                "type": "tool.execution_start",
                "data": {
                    "toolCallId": call_id,
                    "toolName": "bash",
                    "toolTitle": "Collect stage evidence",
                    "arguments": {"command": f"grep -r '{evidence}' ."},
                },
            }
        )
        events.append(
            {
                "type": "tool.execution_complete",
                "data": {
                    "toolCallId": call_id,
                    "success": "true",
                    "result": f"verified {evidence}",
                },
            }
        )
    events.append(
        {
            "type": "assistant.message",
            "data": {"content": f"Rendered payload stays text: {XSS_PAYLOAD}"},
        }
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        "".join(json.dumps(event) + "\n" for event in events), encoding="utf-8"
    )
    return path


def run_replay(session: Path, out: Path, video_dir: Path, shot: Path):
    command = [
        sys.executable,
        str(REPLAY),
        "--session",
        str(session),
        "--stages",
        str(MANIFEST),
        "--out",
        str(out),
        "--record-video-dir",
        str(video_dir),
        "--screenshot",
        str(shot),
        "--speed",
        "6",
        "--hold-ms",
        "50",
    ]
    return subprocess.run(
        command, cwd=ROOT, text=True, capture_output=True, timeout=300, check=False
    )


@pytest.mark.browser
def test_notes_sdlc_replay_renders_every_stage_and_leaves_media(
    page: Page, tmp_path: Path
) -> None:
    session = write_session(tmp_path / "notes-session" / "events.jsonl")
    out = tmp_path / "html" / "notes-replay.html"
    shot = tmp_path / "shots" / "notes-replay.png"
    videos = tmp_path / "video"

    result = run_replay(session, out, videos, shot)

    assert result.returncode == 0, result.stderr[-4000:]
    summary = json.loads(result.stdout)
    stages = expected_stages()
    assert summary["stage_bands"] == len(stages)
    assert summary["rendered"]["stages"] == len(stages)
    assert summary["rendered"]["tools"] == len(
        [entry for entry in manifest() if entry.get("match")]
    )
    assert out.is_file() and out.stat().st_size > 0
    assert shot.is_file() and shot.stat().st_size > 1000
    recordings = [path for path in videos.glob("*.webm") if path.stat().st_size > 0]
    assert recordings, "the replay recorded no video"

    page.goto(out.as_uri())
    expect(page).to_have_title("SDLC run replay")
    expect(page.locator("#meta")).to_contain_text("jeff-gitcode/crewai-demo")
    expect(page.locator("#meta")).to_contain_text("feat/notes-api")

    rendered_stages = page.locator(".bubble.stage .who").all_inner_texts()
    assert rendered_stages == [f"assistant · {stage}" for stage in stages]

    last_three = page.evaluate(
        """() => [...document.querySelectorAll("#stream > *")]
            .slice(-3)
            .map((node) => node.querySelector(".bubble.stage .who")?.innerText ?? "")"""
    )
    assert last_three == [f"assistant · {stage}" for stage in stages[-3:]]

    expect(page.locator(".row.user")).to_have_count(1)
    tools = len([entry for entry in manifest() if entry.get("match")])
    expect(page.locator(".tool .result.ok")).to_have_count(tools)

    body_text = page.locator("body").inner_text()
    assert XSS_PAYLOAD in body_text
    assert page.locator("script").count() == 1
    assert page.evaluate("() => window.__xss") is None


@pytest.mark.browser
def test_replay_fails_loudly_when_a_stage_anchor_finds_nothing(tmp_path: Path) -> None:
    session = write_session(tmp_path / "notes-session" / "events.jsonl")
    broken = json.loads(MANIFEST.read_text(encoding="utf-8"))
    broken[6]["match"] = "notes-api-absent-evidence"
    manifest_copy = tmp_path / "broken-manifest.json"
    manifest_copy.write_text(json.dumps(broken), encoding="utf-8")

    result = subprocess.run(
        [
            sys.executable,
            str(REPLAY),
            "--session",
            str(session),
            "--stages",
            str(manifest_copy),
            "--out",
            str(tmp_path / "unused.html"),
        ],
        cwd=ROOT,
        text=True,
        capture_output=True,
        timeout=120,
        check=False,
    )

    assert result.returncode != 0
    assert "found nothing" in result.stderr
    assert not (tmp_path / "unused.html").exists()
