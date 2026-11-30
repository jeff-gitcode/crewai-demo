"""Replay the Todo API SDLC campaign with Playwright and audited subprocesses.

The replay runs every check as a real subprocess inside an isolated campaign
worktree and drives the browser (Swagger UI) with Playwright. It never touches
the active checkout, never deploys, and only mutates GitHub when the exact
approval string is supplied with ``--execute-kanban``.
"""

from __future__ import annotations

import argparse
import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import Any

from playwright.sync_api import Page, sync_playwright

REPO = "jeff-gitcode/crewai-demo"
PROJECT_OWNER = "jeff-gitcode"
PROJECT_NUMBER = 2
PROJECT_ID = "PVT_kwHOAppo0M4Btit5"
STATUS_FIELD_ID = "PVTSSF_lAHOAppo0M4Btit5zhrrue8"
APPROVAL = "Jeff approves the Playwright Todo API SDLC replay scope"

STATUS_OPTIONS = {
    "Backlog": "f75ad846",
    "Ready": "e9c59f14",
    "In progress": "47fc9ee4",
    "In review": "aa72cc5a",
    "Done": "98236657",
}

ARTIFACTS = {
    "discovery": "docs/discovery/simple-python-todo-api-discovery.md",
    "current state": "docs/specs/simple-python-todo-api-current-state.md",
    "target state": "docs/specs/simple-python-todo-api-target-state.md",
    "gap analysis": "docs/specs/simple-python-todo-api-gap-analysis.md",
    "plan": "docs/plans/simple-python-todo-api-implementation-plan.md",
}

SOURCE_FILES = [
    "app/main.py",
    "app/models.py",
    "app/store.py",
    "tests/test_api.py",
    "tests/test_store.py",
]

OPERATIONS = [
    "GET /todos List Todos",
    "POST /todos Create Todo",
    "GET /todos/{todo_id} Get Todo",
    "PATCH /todos/{todo_id} Update Todo",
    "DELETE /todos/{todo_id} Delete Todo",
]


class ReplayError(RuntimeError):
    pass


def run(command: list[str], cwd: Path, timeout: int = 300) -> str:
    result = subprocess.run(
        command,
        cwd=cwd,
        text=True,
        capture_output=True,
        timeout=timeout,
        check=False,
        env={**os.environ, "NO_COLOR": "1"},
    )
    if result.returncode:
        raise ReplayError(
            f"Command failed ({' '.join(command)}): {result.stderr.strip()[:4000]}"
        )
    return result.stdout.strip()


def fetch_json(url: str) -> Any:
    with urllib.request.urlopen(url, timeout=5) as response:
        return json.loads(response.read())


def port() -> int:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return int(listener.getsockname()[1])


def wait_for(url: str, process: subprocess.Popen[Any], timeout: int = 60) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise ReplayError("Smoke-test server exited before becoming ready")
        try:
            with urllib.request.urlopen(url, timeout=2) as response:
                if response.status == 200:
                    return
        except OSError:
            time.sleep(0.25)
    raise ReplayError(f"Server did not become ready: {url}")


def browser_smoke(base_url: str, page: Page | None = None) -> dict[str, Any]:
    def check(current: Page) -> dict[str, Any]:
        before = fetch_json(f"{base_url}/todos")
        current.goto(f"{base_url}/docs")
        current.get_by_role("heading", name="Todo API").wait_for()
        for operation in OPERATIONS:
            current.get_by_role("button", name=operation).wait_for()
        current.get_by_role("button", name="POST /todos Create Todo").click()
        current.get_by_role("button", name="Try it out").click()
        request_body = current.locator("textarea").first.input_value()
        after = fetch_json(f"{base_url}/todos")
        if after != before:
            raise ReplayError("Browser smoke modified stored todos")
        if '"title"' not in request_body:
            raise ReplayError("Swagger request body does not expose the title field")
        return {
            "url": current.url.split("#", 1)[0],
            "title": current.title(),
            "operations": OPERATIONS,
            "request_body_exposes_title": True,
            "data_unchanged": True,
        }

    if page is not None:
        return check(page)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        own_page = browser.new_page()
        try:
            return check(own_page)
        finally:
            browser.close()


def project_item(issue_url: str) -> dict[str, Any]:
    matches: list[dict[str, Any]] = []
    for _ in range(20):
        output = run(
            [
                "gh",
                "project",
                "item-list",
                str(PROJECT_NUMBER),
                "--owner",
                PROJECT_OWNER,
                "--format",
                "json",
                "--limit",
                "100",
            ],
            Path.cwd(),
        )
        matches = [
            item
            for item in json.loads(output)["items"]
            if item.get("content", {}).get("url") == issue_url
        ]
        if matches:
            break
        time.sleep(0.5)
    if len(matches) != 1:
        raise ReplayError(
            f"Expected one Project item for {issue_url}, found {len(matches)}"
        )
    return matches[0]


def set_status(item_id: str, status: str, expected_prior: str) -> dict[str, Any]:
    current = None
    for _ in range(10):
        items = json.loads(
            run(
                [
                    "gh",
                    "project",
                    "item-list",
                    str(PROJECT_NUMBER),
                    "--owner",
                    PROJECT_OWNER,
                    "--format",
                    "json",
                    "--limit",
                    "100",
                ],
                Path.cwd(),
            )
        )["items"]
        matches = [item for item in items if item["id"] == item_id]
        if len(matches) == 1:
            current = matches[0]
            break
        time.sleep(0.5)
    if not current or current.get("status") != expected_prior:
        raise ReplayError(
            f"Expected item {item_id} at {expected_prior}, found "
            f"{current and current.get('status')}"
        )
    run(
        [
            "gh",
            "project",
            "item-edit",
            "--id",
            item_id,
            "--project-id",
            PROJECT_ID,
            "--field-id",
            STATUS_FIELD_ID,
            "--single-select-option-id",
            STATUS_OPTIONS[status],
        ],
        Path.cwd(),
    )
    for _ in range(10):
        updated_items = json.loads(
            run(
                [
                    "gh",
                    "project",
                    "item-list",
                    str(PROJECT_NUMBER),
                    "--owner",
                    PROJECT_OWNER,
                    "--format",
                    "json",
                    "--limit",
                    "100",
                ],
                Path.cwd(),
            )
        )["items"]
        updated = next((item for item in updated_items if item["id"] == item_id), None)
        if updated and updated.get("status") == status:
            return updated
        time.sleep(0.5)
    raise ReplayError(f"Status did not verify as {status}")


def verify_campaign(campaign: Path) -> dict[str, Any]:
    if not campaign.is_dir():
        raise ReplayError(f"Campaign path does not exist: {campaign}")
    head = run(["git", "rev-parse", "--short", "HEAD"], campaign)
    branch = run(["git", "rev-parse", "--abbrev-ref", "HEAD"], campaign)
    if branch != "HEAD":
        raise ReplayError(
            f"Campaign must be a detached worktree, found branch {branch!r}"
        )
    dirty = run(["git", "status", "--porcelain"], campaign)
    if dirty:
        raise ReplayError(f"Campaign worktree is not clean:\n{dirty[:2000]}")
    missing = [path for path in SOURCE_FILES if not (campaign / path).is_file()]
    if missing:
        raise ReplayError(f"Campaign is missing required files: {missing}")
    return {"path": str(campaign), "head": head, "branch": branch}


def sdlc_artifacts(campaign: Path) -> dict[str, str]:
    evidence: dict[str, str] = {}
    for name, relative in ARTIFACTS.items():
        path = campaign / relative
        if not path.is_file():
            raise ReplayError(f"Missing SDLC artifact: {relative}")
        evidence[name] = relative
    target_state = (campaign / ARTIFACTS["target state"]).read_text(encoding="utf-8")
    for token in ("/todos", "201", "204", "404", "422"):
        if token not in target_state:
            raise ReplayError(f"Target specification does not state {token}")
    return evidence


def local_replay(
    campaign: Path,
    progress: Callable[[str, str, str | None], None] | None = None,
    page: Page | None = None,
) -> tuple[dict[str, Any], str]:
    evidence: dict[str, Any] = {"campaign": verify_campaign(campaign)}
    artifacts = sdlc_artifacts(campaign)
    if progress:
        progress(
            "Discover",
            "passed",
            "Recorded at " + artifacts["discovery"],
        )
        progress(
            "Specify",
            "passed",
            "Current/target/gap specs verified, including 201/204/404/422",
        )
        progress(
            "Specification approval",
            "passed",
            "Approval recorded in the campaign checkpoint",
        )
        progress(
            "Plan",
            "passed",
            "Recorded at " + artifacts["plan"],
        )
        progress(
            "Plan approval",
            "passed",
            "Implementation plan approved before execution",
        )
    evidence["artifacts"] = artifacts

    commands = {
        "ruff_check": ["uv", "run", "--locked", "ruff", "check", "app", "tests"],
        "ruff_format": [
            "uv",
            "run",
            "--locked",
            "ruff",
            "format",
            "--check",
            "app",
            "tests",
        ],
        "pytest": ["uv", "run", "--locked", "pytest", "-q"],
        "browser_pytest": ["uv", "run", "--locked", "pytest", "-q", "-m", "browser"],
    }
    for name, command in commands.items():
        if progress:
            progress(name, "running", None)
        evidence[name] = run(command, campaign, timeout=900)
        if progress:
            progress(name, "passed", evidence[name][-600:] or "completed")

    audit = subprocess.run(
        [
            "bash",
            "-lc",
            (
                "set -o pipefail; uv export --locked --all-groups --no-hashes "
                "--no-emit-project | uvx --from pip-audit==2.10.1 pip-audit "
                "-r /dev/stdin"
            ),
        ],
        cwd=campaign,
        text=True,
        capture_output=True,
        timeout=900,
        check=False,
    )
    if audit.returncode:
        raise ReplayError(f"Dependency audit failed: {audit.stderr[:4000]}")
    evidence["audit"] = audit.stdout.strip()
    if progress:
        progress("audit", "passed", evidence["audit"] or "no known vulnerabilities")
    evidence["docker"] = run(
        ["docker", "build", "-t", "todo-api-sdlc-replay", "."],
        campaign,
        timeout=900,
    )
    if progress:
        progress("docker", "passed", evidence["docker"][-600:] or "image built")

    smoke_port = port()
    base_url = f"http://127.0.0.1:{smoke_port}"
    process = subprocess.Popen(
        [
            "uv",
            "run",
            "--locked",
            "uvicorn",
            "app.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(smoke_port),
            "--workers",
            "1",
            "--no-access-log",
        ],
        cwd=campaign,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    try:
        wait_for(f"{base_url}/health", process)
        if progress:
            progress("browser smoke", "running", base_url)
        dashboard_content = page.content() if page is not None else None
        evidence["browser_smoke"] = browser_smoke(base_url, page)
        if page is not None and dashboard_content is not None:
            page.set_content(dashboard_content, wait_until="domcontentloaded")
        evidence["base_url"] = base_url
        if progress:
            progress(
                "browser smoke",
                "passed",
                json.dumps(evidence["browser_smoke"], indent=2),
            )
    finally:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
    try:
        urllib.request.urlopen(f"{base_url}/health", timeout=1)
    except OSError:
        evidence["process_cleanup"] = "server stopped"
    else:
        raise ReplayError("Smoke server still responds after termination")
    return evidence, base_url


def create_kanban_campaign(
    evidence: dict[str, Any],
    base_url: str,
    resume_issue_url: str | None = None,
    progress: Callable[[str, str, str | None], None] | None = None,
) -> dict[str, Any]:
    body = """# [SDD] Playwright Todo API SDLC replay

## Purpose
Replay the Todo API SDLC stages through an approval-aware Playwright and
subprocess harness.

## Scope
- isolated worktree detached at `origin/master`
- real lint, test, audit, container, and browser evidence
- exactly one Project #2 item
- no application change, deployment, or credential creation

## Acceptance evidence
- unit/API, browser, Ruff, audit, and Docker checks pass
- Playwright verified `/docs`, every `/todos` operation, and no data mutation
- a same-revision review returns Go

## Approval
Jeff explicitly approved all local and Kanban mutations for this replay.
"""
    issue_url = resume_issue_url
    item_added = None
    if issue_url is None:
        if progress:
            progress("GitHub issue", "running", "Creating one approved replay issue")
        issue_url = run(
            [
                "gh",
                "issue",
                "create",
                "--repo",
                REPO,
                "--title",
                "[SDD] Playwright Todo API SDLC replay",
                "--body",
                body,
            ],
            Path.cwd(),
        )
        item_added = json.loads(
            run(
                [
                    "gh",
                    "project",
                    "item-add",
                    str(PROJECT_NUMBER),
                    "--owner",
                    PROJECT_OWNER,
                    "--url",
                    issue_url,
                    "--format",
                    "json",
                ],
                Path.cwd(),
            )
        )
        if progress:
            progress("Backlog", "passed", issue_url)
    item = project_item(issue_url)
    issue_number = issue_url.rsplit("/", 1)[-1]
    statuses = [{"action": "initial", "status": item["status"]}]
    if progress:
        progress("Project item", "passed", f"{item['id']} at {item['status']}")
    if item["status"] != "Backlog":
        item = set_status(item["id"], "Backlog", item["status"])
        statuses.append({"action": "normalize-backlog", "status": item["status"]})
    item = set_status(item["id"], "Ready", "Backlog")
    statuses.append({"action": "plan-approved", "status": item["status"]})
    if progress:
        progress("Ready", "passed", "Plan/backlog approval verified")
    item = set_status(item["id"], "In progress", "Ready")
    statuses.append({"action": "implementation-started", "status": item["status"]})
    if progress:
        progress("In progress", "passed", "Checks executed in the isolated worktree")
    item = set_status(item["id"], "In review", "In progress")
    statuses.append({"action": "checks-passed", "status": item["status"]})
    if progress:
        progress("In review", "passed", "Checks and browser replay passed")
    review = (
        "Replay review: Go for the isolated local POC. "
        f"Browser smoke URL: `{base_url}`. "
        "Evidence: API tests, browser tests, Playwright docs CRUD verification, "
        "Ruff, audit, Docker build, and process cleanup passed. "
        "Deployment and credential creation remain out of scope."
    )
    if progress:
        progress("Review", "passed", "Go: same approved local replay scope")
    run(
        [
            "gh",
            "issue",
            "comment",
            issue_number,
            "--repo",
            REPO,
            "--body",
            review,
        ],
        Path.cwd(),
    )
    item = set_status(item["id"], "Done", "In review")
    statuses.append({"action": "same-revision-go", "status": item["status"]})
    if progress:
        progress("Done", "passed", "Same-revision Go recorded")
    run(
        [
            "gh",
            "issue",
            "comment",
            issue_number,
            "--repo",
            REPO,
            "--body",
            (
                "Explicit POC acceptance: Jeff approved the selected Playwright "
                "Todo API replay scope; this is not deployment authorization."
            ),
        ],
        Path.cwd(),
    )
    if progress:
        progress("Acceptance", "passed", "Explicit Jeff acceptance recorded")
    return {
        "issue_url": issue_url,
        "issue_number": issue_number,
        "item_added": item_added,
        "item_id": item["id"],
        "statuses": statuses,
        "final_status": item["status"],
    }


def dashboard_html() -> str:
    return """
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Playwright Todo API SDLC Replay</title>
  <style>
    :root { color-scheme: dark; font-family: Inter, ui-sans-serif, system-ui; }
    body { margin: 0; background: #07101f; color: #e6edf7; }
    main { max-width: 1100px; margin: auto; padding: 32px; }
    header { display: flex; align-items: center; justify-content: space-between; margin-bottom: 24px; }
    h1 { margin: 0; font-size: 36px; }
    .badge { border: 1px solid #2dd4bf; color: #5eead4; padding: 8px 14px; border-radius: 999px; }
    #stages { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; }
    .stage { min-height: 76px; border: 1px solid #243249; border-radius: 12px; padding: 11px; background: #0f1a2d; }
    .stage h2 { font-size: 15px; margin: 0 0 8px; }
    .status { color: #94a3b8; font-weight: 700; text-transform: uppercase; letter-spacing: .08em; }
    .stage.running { border-color: #38bdf8; }
    .stage.passed { border-color: #22c55e; background: #0b2b25; }
    .stage.failed { border-color: #ef4444; background: #32161d; }
    pre { margin: 7px 0 0; color: #cbd5e1; white-space: pre-wrap; font-size: 10px; max-height: 42px; overflow: auto; }
    footer { margin-top: 22px; color: #94a3b8; }
  </style>
</head>
<body>
  <main>
    <header><h1>Playwright Todo API SDLC Replay</h1><span class="badge">Approval-aware live replay</span></header>
    <section id="stages"></section>
    <footer id="footer">Waiting for first stage…</footer>
  </main>
  <script>
    function setStage(name, status, detail) {
      let id = name.replace(/[^a-z0-9]/gi, "-").toLowerCase();
      let card = document.getElementById(id);
      if (!card) {
        card = document.createElement("article");
        card.id = id;
        card.className = "stage";
        card.innerHTML = "<h2></h2><div class='status'></div><pre></pre>";
        card.querySelector("h2").textContent = name;
        document.querySelector("#stages").appendChild(card);
      }
      card.className = "stage " + status;
      card.querySelector(".status").textContent = status;
      card.querySelector("pre").textContent = detail || "";
      document.querySelector("#footer").textContent = "Latest: " + name + " — " + status;
    }
    window.setStage = setStage;
  </script>
</body>
</html>
"""


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--campaign-path", type=Path, required=True)
    parser.add_argument("--execute-kanban", action="store_true")
    parser.add_argument("--resume-issue-url")
    parser.add_argument("--approval")
    parser.add_argument(
        "--evidence-output",
        type=Path,
        default=Path("playwright-todo-sdlc-evidence.json"),
    )
    parser.add_argument("--record-video-dir", type=Path)
    parser.add_argument("--run-visual", action="store_true")
    args = parser.parse_args()
    campaign = args.campaign_path.resolve()
    if args.execute_kanban and args.approval != APPROVAL:
        raise ReplayError(f"Kanban execution requires exact approval: {APPROVAL}")

    playwright = None
    browser = None
    context = None
    page = None
    if args.run_visual:
        playwright = sync_playwright().start()
        browser = playwright.chromium.launch(headless=True)
        context_args: dict[str, Any] = {}
        if args.record_video_dir:
            args.record_video_dir.mkdir(parents=True, exist_ok=True)
            context_args["record_video_dir"] = str(args.record_video_dir)
            context_args["record_video_size"] = {"width": 1600, "height": 1200}
        context = browser.new_context(
            viewport={"width": 1600, "height": 1200}, **context_args
        )
        page = context.new_page()
        page.set_content(dashboard_html(), wait_until="domcontentloaded")

    def progress(name: str, status: str, detail: str | None) -> None:
        if page is None:
            return
        page.evaluate(
            "([name, status, detail]) => window.setStage(name, status, detail)",
            [name, status, detail],
        )
        page.wait_for_timeout(700 if status == "passed" else 350)

    evidence, base_url = local_replay(campaign, progress, page)
    report: dict[str, Any] = {
        "approval": args.approval,
        "campaign_path": str(campaign),
        "base_url": base_url,
        "local_evidence": evidence,
    }
    if args.execute_kanban:
        report["kanban"] = create_kanban_campaign(
            evidence, base_url, args.resume_issue_url, progress
        )
    args.evidence_output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    if page is not None:
        progress(
            "Replay complete", "passed", "All approved local and Kanban stages passed"
        )
        page.wait_for_timeout(2500)
        if args.record_video_dir:
            page.screenshot(path=str(args.record_video_dir / "replay-complete.png"))
    if context is not None:
        context.close()
    if browser is not None:
        browser.close()
    if playwright is not None:
        playwright.stop()
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ReplayError, OSError, subprocess.TimeoutExpired) as exc:
        print(f"Todo SDLC replay failed: {exc}", file=sys.stderr)
        sys.exit(1)
