"""End-to-end test for the Add Notes API chat runbook.

The runbook is the deliverable, so it is verified the way a reader meets it:
rendered to a page, opened in Chromium, and checked for the steps, gates, and
scope it claims. A runbook that renders as broken Markdown, loses a gate, or
links to a file that does not exist fails here rather than in review.
"""

from __future__ import annotations

import re
import subprocess
import sys
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

ROOT = Path(__file__).resolve().parents[1]
VIEWER = ROOT / "scripts" / "runbook_view.py"
RUNBOOK = ROOT / "docs" / "sdlc" / "add-notes-api-chat-runbook.md"

STOP_GATES = [
    "specification approval",
    "plan approval",
    "backlog approval",
    "implementation review, before CI/CD",
    "deployment approval",
    "POC acceptance",
]
REPLY_GATES = STOP_GATES[:-1]
HEADINGS = [
    "## Stage",
    "## Feature",
    "## Outcome",
    "## Evidence",
    "## Artifact",
    "## Remaining Decisions",
    "## Next Stage",
    "## Stop Reason",
]
DISPOSITIONS = [
    "Deployment decision: deployed",
    "Deployment decision: prepared, not applied",
    "Deployment decision: deferred",
]
KANBAN = ["Backlog", "Ready", "In progress", "In review", "Done"]


@pytest.fixture(scope="module")
def served(tmp_path_factory: pytest.TempPathFactory) -> tuple[str, Path]:
    """Render the runbook and serve the repository root over HTTP."""
    out = tmp_path_factory.mktemp("runbook") / "add-notes-api.html"
    result = subprocess.run(
        [sys.executable, str(VIEWER), "--runbook", str(RUNBOOK), "--out", str(out)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr

    handler = partial(SimpleHTTPRequestHandler, directory=str(ROOT))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}", out
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


@pytest.mark.browser
def test_every_step_renders_in_order(served: tuple[str, Path], page: Page) -> None:
    _, out = served
    page.goto(out.as_uri())

    expect(page.locator("h1")).to_have_text(re.compile("Add Notes API — Chat Runbook"))
    expect(page.locator("h2#the-steps")).to_be_visible()
    expect(page.locator("h2#step-0.step")).to_be_visible()
    expect(page.locator("h2#step-1.step")).to_be_visible()

    steps = (
        page.locator("h2#the-steps ~ table").first.locator("tbody tr").all_inner_texts()
    )
    numbers = [text.split("\t")[0].strip() for text in steps]
    assert numbers == [str(n) for n in range(2, 17)], numbers
    assert "Closeout" in steps[-1]


@pytest.mark.browser
def test_gates_and_tables_survive_rendering(
    served: tuple[str, Path], page: Page
) -> None:
    _, out = served
    page.goto(out.as_uri())

    gates = page.locator("strong.gate").all_inner_texts()
    assert len(gates) == len(STOP_GATES), gates
    for gate in STOP_GATES:
        assert any(gate in text for text in gates), gate

    body = page.inner_text("#runbook")
    for heading in HEADINGS:
        assert heading.removeprefix("## ") in body
    blocks = page.locator("pre").all_inner_texts()
    report = [b.splitlines() for b in blocks if "Stop Reason" in b]
    assert len(report) == 1, blocks
    assert report[0] == HEADINGS

    for disposition in DISPOSITIONS:
        assert disposition in body

    for status in KANBAN:
        assert status in body
    lines = body.splitlines()
    start = next(n for n, line in enumerate(lines) if "(creation) →" in line)
    end = next(
        n for n, line in enumerate(lines[start:], start) if "Done (clean" in line
    )
    route = " ".join(lines[start : end + 1])
    positions = [route.index(status) for status in KANBAN]
    assert positions == sorted(positions), route


@pytest.mark.browser
def test_scope_and_request_tables_are_real_tables(
    served: tuple[str, Path], page: Page
) -> None:
    _, out = served
    page.goto(out.as_uri())

    tables = page.locator("table")
    assert tables.count() >= 5

    scope = page.locator("h2#scope-of-the-spec ~ table").first
    rows = scope.locator("tbody tr").all_inner_texts()
    assert [row.split("\t")[0].strip() for row in rows] == [
        f"N{n}" for n in range(1, 9)
    ]

    replies = page.locator("h2#gate-replies ~ table").first
    assert replies.locator("tbody tr").count() == len(REPLY_GATES)


@pytest.mark.browser
def test_relative_links_resolve(served: tuple[str, Path], page: Page) -> None:
    base, out = served
    page.goto(out.as_uri())

    hrefs = page.locator("main a[href]").evaluate_all(
        "links => links.map(l => l.getAttribute('href'))"
    )
    assert hrefs, "runbook has no links"
    missing = [href for href in hrefs if not (ROOT / "docs" / "sdlc" / href).exists()]
    assert not missing, missing

    for href in hrefs:
        response = page.request.get(f"{base}/docs/sdlc/{href}")
        assert response.ok, (href, response.status)


@pytest.mark.browser
def test_page_has_no_leaked_markdown(served: tuple[str, Path], page: Page) -> None:
    _, out = served
    page.goto(out.as_uri())

    text = page.inner_text("#runbook")
    assert "| ---" not in text
    assert "```" not in text
    assert page.locator("h1").count() == 1


def test_viewer_fails_when_runbook_is_missing(tmp_path: Path) -> None:
    out = tmp_path / "absent.html"
    result = subprocess.run(
        [
            sys.executable,
            str(VIEWER),
            "--runbook",
            str(tmp_path / "no-such-runbook.md"),
            "--out",
            str(out),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 2
    assert "runbook not found" in result.stderr
    assert not out.exists()
