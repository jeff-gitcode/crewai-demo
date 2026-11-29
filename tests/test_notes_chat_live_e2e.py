import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest
from playwright.sync_api import expect, sync_playwright

from scripts.notes_sdlc_agent import DOC_FILES, parse_runbook
from scripts.notes_sdlc_chat_view import ChatServer

REPO = Path(__file__).resolve().parents[1]
LIVE_GATES = [
    "Specification",
    "Plan",
    "Backlog",
    "Implementation review",
    "Deployment",
]
RUN_TIMEOUT_S = 1800

pytestmark = pytest.mark.skipif(
    not os.environ.get("NOTES_LIVE"),
    reason="live engine run; set NOTES_LIVE=1 with the engine key configured",
)


def test_live_sdlc_run_answers_gates_through_chat_ui(tmp_path):
    worktree = tmp_path / "worktree"
    subprocess.run(
        ["git", "-C", str(REPO), "worktree", "add", "--detach", str(worktree), "HEAD"],
        check=True,
    )
    log = tmp_path / "chat.jsonl"
    _, _, _, replies = parse_runbook()
    runner = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "scripts.notes_sdlc_agent",
            "--worktree",
            str(worktree),
            "--log",
            str(log),
            "--interactive",
        ],
        cwd=REPO,
    )
    answered: list[str] = []
    video_dir = tmp_path / "video"
    trace_path = tmp_path / "trace.zip"
    try:
        with ChatServer(log) as server, sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            context = browser.new_context(
                viewport={"width": 1280, "height": 900},
                record_video_dir=str(video_dir),
            )
            context.tracing.start(screenshots=True, snapshots=True)
            page = context.new_page()
            try:
                page.goto(server.url)
                deadline = time.time() + RUN_TIMEOUT_S
                while runner.poll() is None:
                    assert time.time() < deadline, "live run exceeded its timeout"
                    approve = page.locator("#approve")
                    if not approve.is_visible():
                        page.wait_for_timeout(300)
                        continue
                    gate = approve.inner_text().split("· ", 1)[-1]
                    page.locator("#reply").press_sequentially(
                        replies.get(gate, "Approve; continue."), delay=10
                    )
                    approve.click()
                    answered.append(gate)
                    expect(page.locator('[data-kind="gate"]')).to_have_count(
                        len(answered), timeout=15_000
                    )
                expect(page.locator("#footer")).to_contain_text("done", timeout=30_000)
            finally:
                context.tracing.stop(path=str(trace_path))
                context.close()
                browser.close()
        assert runner.wait(timeout=60) == 0
        assert answered == LIVE_GATES
        state = json.loads(log.with_suffix(".state.json").read_text(encoding="utf-8"))
        assert state["status"] == "done"
        for paths in DOC_FILES.values():
            for path in paths:
                assert (worktree / path).is_file(), f"missing artifact: {path}"
        assert (worktree / "tests" / "test_notes_api.py").is_file()
    finally:
        if runner.poll() is None:
            runner.kill()
            runner.wait(timeout=30)
        subprocess.run(
            ["git", "-C", str(REPO), "worktree", "remove", "--force", str(worktree)],
            check=False,
        )
