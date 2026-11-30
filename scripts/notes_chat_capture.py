"""Record a live SDLC agent chat in Chromium and extract its tool calls as a trace.

Serves the runner's JSONL chat log through the chat viewer, opens it in headless
Chromium with video recording, and screenshots each step as it appears. Tool
events in the log become ``trace.json`` steps that the agent-replay skill can
consume.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

from playwright.sync_api import Page, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))

from notes_sdlc_chat_view import ChatServer, read_state

TERMINAL = {"done", "failed"}


def tool_steps(log: Path) -> list[dict[str, Any]]:
    steps: list[dict[str, Any]] = []
    for line in log.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        event = json.loads(line)
        if event.get("kind") != "tool" or "tool" not in event:
            continue
        args = {k: event[k] for k in ("path", "command", "code") if k in event}
        steps.append(
            {
                "seq": event["seq"],
                "step": event["step"],
                "tool": event["tool"],
                "args": args,
                "status": "error" if event.get("code") not in (None, 0) else "ok",
                "text": event["text"],
            }
        )
    return steps


def read_status(page: Page) -> tuple[str, str]:
    status = page.locator("#status").get_attribute("data-status") or "pending"
    stage = page.locator("#stage").inner_text()
    return status, stage


def viewer_idle(page: Page, served_count: int) -> bool:
    """True once every served event is rendered and no reply is still typing out."""
    return page.evaluate(
        "n => document.querySelectorAll('article.bubble').length >= n"
        " && !document.querySelector('.typing')",
        served_count,
    )


def approve_gate(
    page: Page,
    served: Path,
    event: dict[str, Any],
    final_state: dict[str, Any],
    started: float,
) -> None:
    """Approve a gate through the chat UI: type the reply and click Approve."""
    write_state(
        served,
        {
            **final_state,
            "status": "running",
            "step": event.get("step", 0),
            "elapsed": round(time.time() - started, 1),
            "awaiting": {
                "step": event.get("step", 0),
                "stage": event.get("stage", ""),
                "gate": event.get("gate", ""),
            },
        },
    )
    gates_before = page.locator('[data-kind="gate"]').count()
    page.locator("#approve").wait_for(state="visible", timeout=10_000)
    page.locator("#reply").press_sequentially(event["text"], delay=30)
    page.locator("#approve").click()
    page.wait_for_function(
        "count => document.querySelectorAll('[data-kind=\"gate\"]').length > count",
        arg=gates_before,
        timeout=10_000,
    )


def write_state(log: Path, payload: dict[str, Any]) -> None:
    log.with_suffix(".state.json").write_text(json.dumps(payload), encoding="utf-8")


def capture(
    log: Path, out: Path, timeout: int, replay_delay: float | None = None
) -> dict[str, Any]:
    out.mkdir(parents=True, exist_ok=True)
    video_dir = out / "video"
    shots = out / "screenshots"
    shots.mkdir(exist_ok=True)
    started = time.time()
    last_stage = ""
    status = "pending"

    pending: list[str] = []
    final_state: dict[str, Any] = {}
    served = log
    if replay_delay is not None:
        pending = [
            line
            for line in log.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        final_state = read_state(log)
        served = out / "replay" / log.name
        served.parent.mkdir(parents=True, exist_ok=True)
        served.write_text("", encoding="utf-8")
        write_state(
            served, {**final_state, "status": "running", "step": 0, "elapsed": 0}
        )
    next_due = started

    with (
        ChatServer(served, title=f"SDLC chat · {log.stem}") as server,
        sync_playwright() as playwright,
    ):
        browser = playwright.chromium.launch(headless=True)
        context = browser.new_context(
            viewport={"width": 1280, "height": 900},
            record_video_dir=str(video_dir),
            record_video_size={"width": 1280, "height": 900},
        )
        page = context.new_page()
        page.goto(server.url)
        shot_context = browser.new_context(viewport={"width": 1280, "height": 900})
        shot_page = shot_context.new_page()
        shot_page.goto(server.url)
        written = 0
        while time.time() - started < timeout:
            page.wait_for_timeout(500)
            if pending and time.time() >= next_due and viewer_idle(page, written):
                line = pending.pop(0)
                event = json.loads(line)
                next_due = time.time() + replay_delay
                written += 1
                if event.get("kind") == "gate":
                    approve_gate(page, served, event, final_state, started)
                    continue
                with served.open("a", encoding="utf-8") as handle:
                    handle.write(line + "\n")
                write_state(
                    served,
                    {
                        **final_state,
                        "status": "running"
                        if pending
                        else final_state.get("status", "done"),
                        "step": event.get("step", 0),
                        "elapsed": round(time.time() - started, 1),
                    },
                )
            status, stage = read_status(page)
            if stage != last_stage:
                last_stage = stage
                shot_page.reload()
                shot_page.wait_for_timeout(300)
                shot_page.evaluate("document.getElementById('log').scrollTop = 1e9")
                shot_page.screenshot(path=str(shots / f"{stage.replace(' ', '-')}.png"))
            if status in TERMINAL and viewer_idle(page, written):
                break
        page.wait_for_timeout(3000)
        shot_page.reload()
        shot_page.wait_for_timeout(300)
        shot_page.evaluate("document.getElementById('log').scrollTop = 1e9")
        shot_page.screenshot(path=str(shots / "final.png"))
        video = page.video.path() if page.video else None
        shot_context.close()
        context.close()
        browser.close()

    steps = tool_steps(log)
    trace = {
        "traceId": log.stem,
        "source": str(log),
        "status": status,
        "video": str(video) if video else None,
        "steps": steps,
    }
    (out / "trace.json").write_text(json.dumps(trace, indent=2), encoding="utf-8")
    return trace


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--log", type=Path, required=True, help="runner JSONL log")
    parser.add_argument("--out", type=Path, required=True, help="output directory")
    parser.add_argument("--timeout", type=int, default=3600, help="seconds to wait")
    parser.add_argument(
        "--replay-delay",
        type=float,
        default=None,
        help="replay the finished log into the chat UI one event every N seconds",
    )
    args = parser.parse_args()
    if not args.log.is_file():
        print(f"chat log not found: {args.log}", file=sys.stderr)
        return 2
    trace = capture(args.log, args.out, args.timeout, args.replay_delay)
    print(
        f"status={trace['status']} tool_steps={len(trace['steps'])} "
        f"trace={args.out / 'trace.json'}"
    )
    return 0 if trace["status"] == "done" else 1


if __name__ == "__main__":
    sys.exit(main())
