import shutil
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect, sync_playwright

from scripts.notes_chat_capture import capture
from scripts.notes_sdlc_chat_view import ChatServer

FIXTURES = Path(__file__).parent / "fixtures"
SDLC_STAGES = [
    "entry",
    "triage",
    *["1 Discover"] * 2,
    "1 Discover (report)",
    *["2 Specify"] * 9,
    "user",
    *["3 Plan"] * 4,
    "user",
    *["4 Backlog"] * 3,
    "4 Backlog (ready)",
    *["5 Implement"] * 9,
    "",
    *["5 Implement"] * 4,
    *["6 Test"] * 4,
    *["7 CI/CD"] * 2,
    *["8 Review"] * 3,
    *["9 Prepare deployment"] * 5,
    "10 Deploy",
    *["Closeout"] * 3,
]
TOOL_STEPS = 34
TOOL_ERRORS = 3


@pytest.fixture
def chat_log(tmp_path: Path) -> Path:
    log = tmp_path / "chat.jsonl"
    shutil.copy(FIXTURES / "notes-sdlc-real-run.jsonl", log)
    shutil.copy(
        FIXTURES / "notes-sdlc-real-run.state.json", log.with_suffix(".state.json")
    )
    return log


def check_chat_ui(page: Page) -> None:
    expect(page.locator("#status")).to_have_attribute("data-status", "done")
    expect(page.locator("article.bubble")).to_have_count(len(SDLC_STAGES))
    stages = page.locator("article.bubble").evaluate_all(
        "els => els.map(e => e.dataset.stage)"
    )
    assert stages == SDLC_STAGES

    entry = page.locator('article.bubble[data-role="user"][data-kind="message"]')
    expect(entry.first).to_contain_text('Run the SDLC for "Add Notes API"')
    gate = page.locator('article.bubble[data-kind="gate"]')
    expect(gate.first).to_contain_text("Approve the specification; continue to plan.")

    expect(page.get_by_text("def _active_notes(")).to_be_visible()
    expect(page.get_by_text("I001 [*] Import block is un-sorted")).to_be_visible()
    expect(page.get_by_text("23 passed in 0.41s").first).to_be_visible()
    expect(
        page.get_by_text("Checkpoint written; acceptance criteria verified")
    ).to_be_visible()
    assert "```" not in page.inner_text("body")


@pytest.mark.browser
def test_full_sdlc_run_replays_in_chat_ui(chat_log: Path, tmp_path: Path) -> None:
    out = tmp_path / "out"

    trace = capture(chat_log, out, timeout=300, replay_delay=2.5)

    assert trace["status"] == "done"
    assert len(trace["steps"]) == TOOL_STEPS
    assert sum(step["status"] == "error" for step in trace["steps"]) == TOOL_ERRORS
    assert trace["steps"][-1]["status"] == "ok"
    assert (out / "screenshots" / "final.png").is_file()
    assert trace["video"] and Path(trace["video"]).is_file()

    replayed = out / "replay" / chat_log.name
    with (
        ChatServer(replayed, title="SDLC chat · test") as server,
        sync_playwright() as playwright,
    ):
        browser = playwright.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(server.url)
        check_chat_ui(page)
        browser.close()
