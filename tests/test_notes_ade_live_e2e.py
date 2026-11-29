import json
import os
import subprocess
import time
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

from scripts.notes_sdlc_agent import DOC_FILES, parse_runbook

REPO = Path(__file__).resolve().parents[1]
ADE_URL = os.environ.get("ADE_URL", "http://127.0.0.1:6768/")
ADE_PROFILE = os.environ.get("ADE_PROFILE", "/tmp/ade/profile")
ADE_WORKTREE_LABEL = "driftfish (playwright-delivery)"
ADE_TERMINAL_TITLE = "notes-sdlc-live"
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
    reason="live engine run; set NOTES_LIVE=1 with ADE paired in ADE_PROFILE",
)


def _read_state(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def test_live_sdlc_run_driven_through_ade_terminal(tmp_path):
    worktree = tmp_path / "worktree"
    subprocess.run(
        ["git", "-C", str(REPO), "worktree", "add", "--detach", str(worktree), "HEAD"],
        check=True,
    )
    log = tmp_path / "chat.jsonl"
    state_path = log.with_suffix(".state.json")
    _, _, _, replies = parse_runbook()
    command = (
        f"cd {REPO} && {REPO / '.venv' / 'bin' / 'python'} -m scripts.notes_sdlc_agent "
        f"--worktree {worktree} --log {log} --terminal"
    )
    video_dir = tmp_path / "video"
    trace_path = tmp_path / "trace.zip"
    answered: list[str] = []
    try:
        with sync_playwright() as playwright:
            context = playwright.chromium.launch_persistent_context(
                ADE_PROFILE,
                headless=True,
                viewport={"width": 1400, "height": 900},
                record_video_dir=str(video_dir),
            )
            context.tracing.start(screenshots=True, snapshots=True)
            page = context.new_page()
            try:
                page.goto(ADE_URL, wait_until="networkidle")
                page.get_by_text(ADE_WORKTREE_LABEL).first.click()
                page.get_by_text(ADE_TERMINAL_TITLE).first.click()
                terminal = page.locator(".xterm:visible").first
                terminal.wait_for(timeout=30_000)
                terminal.click()
                page.keyboard.type(command, delay=5)
                page.keyboard.press("Enter")

                deadline = time.time() + RUN_TIMEOUT_S
                while True:
                    assert time.time() < deadline, "live run exceeded its timeout"
                    state = _read_state(state_path)
                    if state.get("status") in ("done", "failed"):
                        break
                    awaiting = state.get("awaiting")
                    if awaiting and awaiting.get("gate") not in answered:
                        gate = awaiting["gate"]
                        terminal.click()
                        page.keyboard.type(
                            replies.get(gate, "Approve; continue."), delay=10
                        )
                        page.keyboard.press("Enter")
                        answered.append(gate)
                    page.wait_for_timeout(1000)
            finally:
                context.tracing.stop(path=str(trace_path))
                context.close()

        assert answered == LIVE_GATES
        state = _read_state(state_path)
        assert state.get("status") == "done"
        for paths in DOC_FILES.values():
            for path in paths:
                assert (worktree / path).is_file(), f"missing artifact: {path}"
        assert (worktree / "tests" / "test_notes_api.py").is_file()
        result = subprocess.run(
            [
                str(REPO / ".venv" / "bin" / "python"),
                "-m",
                "pytest",
                "-q",
                "tests/test_notes_api.py",
            ],
            cwd=worktree,
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0, result.stdout + result.stderr
    finally:
        subprocess.run(
            ["git", "-C", str(REPO), "worktree", "remove", "--force", str(worktree)],
            check=False,
        )
