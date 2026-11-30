import re
import socket
import subprocess
import sys
import time
import urllib.request
from collections.abc import Iterator
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

REPO_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def smoke_html(tmp_path: Path) -> Path:
    page = tmp_path / "smoke.html"
    page.write_text(
        """
<!doctype html>
<html lang="en">
  <head><title>Todo API browser smoke test</title></head>
  <body>
    <h1>Todo API</h1>
    <button id="run">Run smoke check</button>
    <output id="result"></output>
    <script>
      document.querySelector("#run").addEventListener("click", () => {
        document.querySelector("#result").textContent = "ready";
      });
    </script>
  </body>
</html>
""".strip(),
        encoding="utf-8",
    )
    return page


@pytest.mark.browser
def test_playwright_browser_smoke(page: Page, smoke_html: Path) -> None:
    page.goto(smoke_html.as_uri())

    expect(page).to_have_title("Todo API browser smoke test")
    expect(page.get_by_role("heading", name="Todo API")).to_be_visible()
    page.get_by_role("button", name="Run smoke check").click()
    expect(page.locator("#result")).to_have_text("ready")


def _free_port() -> int:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return int(listener.getsockname()[1])


@pytest.fixture(scope="module")
def live_api() -> Iterator[str]:
    port = _free_port()
    base_url = f"http://127.0.0.1:{port}"
    process = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--workers",
            "1",
            "--no-access-log",
        ],
        cwd=REPO_ROOT,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.STDOUT,
    )
    try:
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            if process.poll() is not None:
                pytest.fail("Live API exited before becoming ready")
            try:
                with urllib.request.urlopen(f"{base_url}/health", timeout=1):
                    break
            except OSError:
                time.sleep(0.25)
        else:
            pytest.fail(f"Live API did not become ready at {base_url}")
        yield base_url
    finally:
        process.terminate()
        process.wait(timeout=10)


@pytest.mark.browser
def test_agent_docs_step_replayed_deterministically(page: Page, live_api: str) -> None:
    before = page.request.get(f"{live_api}/todos").json()

    page.goto(f"{live_api}/docs")
    expect(page.get_by_role("heading", name="Todo API")).to_be_visible()
    expect(page.get_by_role("button", name="GET /todos List Todos")).to_be_visible()

    page.get_by_role("button", name="POST /todos Create Todo").click()
    expect(page.get_by_role("button", name="Try it out")).to_be_visible()
    page.get_by_role("button", name="Try it out").click()

    request_body = page.locator("textarea").first.input_value()
    assert '"title"' in request_body
    assert '"completed"' in request_body

    expect(page).to_have_url(re.compile(r"/docs(?:#.*)?$"))
    assert page.request.get(f"{live_api}/todos").json() == before
