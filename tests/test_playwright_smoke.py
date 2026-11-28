from pathlib import Path

import pytest
from playwright.sync_api import Browser, expect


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
def test_playwright_browser_smoke(browser: Browser, smoke_html: Path) -> None:
    page = browser.new_page()
    page.goto(smoke_html.as_uri())

    expect(page).to_have_title("Todo API browser smoke test")
    expect(page.get_by_role("heading", name="Todo API")).to_be_visible()
    page.get_by_role("button", name="Run smoke check").click()
    expect(page.locator("#result")).to_have_text("ready")

    page.close()
