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
LIVE_GATES = [
    "Specification",
    "Plan",
    "Backlog",
    "Implementation review",
    "Deployment",
]
RUN_TIMEOUT_S = 2400
IDLE_NUDGE_S = 45
FINAL_REPLY = os.environ.get("NOTES_FINAL_REPLY", "Accept POC")

pytestmark = pytest.mark.skipif(
    not os.environ.get("NOTES_LIVE"),
    reason="live Copilot CLI run; set NOTES_LIVE=1 with ADE paired in ADE_PROFILE",
)


def _orca(*args: str) -> dict:
    out = subprocess.run(
        ["orca", *args, "--json"], capture_output=True, text=True, check=True
    )
    return json.loads(out.stdout)["result"]


def _send(terminal, page, text: str) -> None:
    terminal.click()
    page.keyboard.type(text, delay=10)
    page.keyboard.press("Enter")


def _is_busy(handle: str) -> bool:
    tail = _orca("terminal", "read", "--terminal", handle, "--screen")["terminal"][
        "tail"
    ]
    return "ctrl+c interrupt" in "\n".join(tail[-6:])


def _read_status(path: Path) -> tuple[list[str], str | None]:
    gates: list[str] = []
    status = None
    if not path.exists():
        return gates, status
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("GATE "):
            gates.append(line[len("GATE ") :].strip())
        elif line.startswith("STATUS "):
            status = line[len("STATUS ") :].strip()
    return gates, status


def _prompt(gate_file: Path) -> str:
    entry, _, _, _ = parse_runbook()
    return (
        f"{entry} At each gate, append a line 'GATE <gate name>' to {gate_file}, "
        "where the gate name is exactly one of: "
        f"{', '.join(LIVE_GATES)}. Use these five gates only, in that order. Then end "
        "your turn and wait for my reply typed in this chat before continuing. Do not "
        "use the ask_user tool for gates. When the whole run is "
        f"finished, append 'STATUS done' (or 'STATUS failed') to {gate_file}. "
        "Write every artifact at exactly these paths, with no renaming. Writing the "
        "CI workflow file is required even though you will not push or run CI: "
        f"{', '.join(path for paths in DOC_FILES.values() for path in paths)}."
    )


def test_live_sdlc_run_driven_through_copilot_cli_in_ade(tmp_path):
    worktree = tmp_path / "worktree"
    subprocess.run(
        ["git", "-C", str(REPO), "worktree", "add", "--detach", str(worktree), "HEAD"],
        check=True,
    )
    gate_file = tmp_path / "gates.log"
    gate_file.write_text("", encoding="utf-8")
    _, _, _, replies = parse_runbook()
    title = f"notes-sdlc-copilot-{int(time.time())}"
    handle = _orca(
        "terminal",
        "create",
        "--worktree",
        f"path:{REPO}",
        "--title",
        title,
        "--focus",
    )["terminal"]["handle"]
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
                page.get_by_text(title).first.click()
                terminal = page.locator(".xterm:visible").first
                terminal.wait_for(timeout=30_000)
                terminal.click()
                page.keyboard.type(f"cd {worktree} && copilot --allow-all", delay=5)
                page.keyboard.press("Enter")
                page.wait_for_timeout(45_000)
                page.keyboard.type(_prompt(gate_file), delay=5)
                page.keyboard.press("Enter")

                deadline = time.time() + RUN_TIMEOUT_S
                status = None
                idle_since = None
                last_nudge = 0.0

                def answer(gate: str) -> None:
                    _send(terminal, page, replies.get(gate, "Approve; continue."))
                    answered.append(gate)

                while status is None:
                    assert time.time() < deadline, "live run exceeded its timeout"
                    gates, status = _read_status(gate_file)
                    busy = _is_busy(handle)
                    now = time.time()
                    idle_since = None if busy else (idle_since or now)
                    next_gate = (
                        LIVE_GATES[len(answered)]
                        if len(answered) < len(LIVE_GATES)
                        else None
                    )
                    if next_gate and next_gate in gates and not busy and status is None:
                        answer(next_gate)
                        idle_since = None
                    elif (
                        idle_since is not None
                        and now - idle_since > IDLE_NUDGE_S
                        and now - last_nudge > IDLE_NUDGE_S
                        and status is None
                    ):
                        if len(answered) < len(LIVE_GATES):
                            answer(LIVE_GATES[len(answered)])
                        else:
                            _send(terminal, page, FINAL_REPLY)
                        last_nudge = now
                        idle_since = None
                    page.wait_for_timeout(2000)
                assert status == "done", f"Copilot run ended with status {status}"
            finally:
                _orca(
                    "terminal",
                    "send",
                    "--terminal",
                    handle,
                    "--text",
                    "/exit",
                    "--enter",
                )
                context.tracing.stop(path=str(trace_path))
                context.close()

        assert answered == LIVE_GATES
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
