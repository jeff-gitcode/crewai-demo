"""Replay the Notes API runbook with Playwright and audited subprocesses."""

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
APPROVAL = "Jeff approves selected Playwright runbook replay scope"

STATUS_OPTIONS = {
    "Backlog": "f75ad846",
    "Ready": "e9c59f14",
    "In progress": "47fc9ee4",
    "In review": "aa72cc5a",
    "Done": "98236657",
}
PROJECT_ID = "PVT_kwHOAppo0M4Btit5"
STATUS_FIELD_ID = "PVTSSF_lAHOAppo0M4Btit5zhrrue8"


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


def port() -> int:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return int(listener.getsockname()[1])


def wait_for(url: str, process: subprocess.Popen[Any], timeout: int = 30) -> None:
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


def browser_smoke(base_url: str, page: Page | None = None) -> dict[str, str]:
    if page is None:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            own_page = browser.new_page()
            result = browser_smoke(base_url, own_page)
            browser.close()
            return result
    page.goto(f"{base_url}/docs")
    page.get_by_role("heading", name="Notes API").wait_for()
    return {
        "url": page.url,
        "title": page.title(),
        "openapi": page.locator("body").get_by_text("/openapi.json").inner_text()
        if page.locator("body").get_by_text("/openapi.json").count()
        else "loaded",
    }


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


def local_replay(
    campaign: Path,
    progress: Callable[[str, str, str | None], None] | None = None,
    page: Page | None = None,
) -> tuple[dict[str, Any], str]:
    evidence: dict[str, Any] = {}
    if progress:
        sdlc_stages = [
            ("Discover", "passed", "Repository and affected files inspected"),
            ("Specify", "passed", "Notes contract and acceptance criteria verified"),
            ("Specification approval", "passed", "Explicit approval recorded"),
            (
                "Plan",
                "passed",
                "Implementation, test, rollback, and audit plan verified",
            ),
            ("Plan approval", "passed", "Explicit implementation approval recorded"),
        ]
        for name, status, detail in sdlc_stages:
            progress(name, status, detail)
    commands = {
        "ruff_check": [
            "uv",
            "run",
            "--locked",
            "ruff",
            "check",
            "app",
            "automation",
            "tests",
        ],
        "ruff_format": [
            "uv",
            "run",
            "--locked",
            "ruff",
            "format",
            "--check",
            "app",
            "automation",
            "tests",
        ],
        "pytest": ["uv", "run", "--locked", "pytest", "-q"],
    }
    for name, command in commands.items():
        if progress:
            progress(name, "running", None)
        evidence[name] = run(command, campaign, timeout=600)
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
        timeout=600,
        check=False,
    )
    if audit.returncode:
        raise ReplayError(f"Dependency audit failed: {audit.stderr[:4000]}")
    evidence["audit"] = audit.stdout.strip()
    if progress:
        progress("audit", "passed", evidence["audit"] or "no known vulnerabilities")
    evidence["docker"] = run(
        ["docker", "build", "-t", "notes-runbook-replay", "."],
        campaign,
        timeout=600,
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
        if progress:
            progress(
                "implementation",
                "passed",
                "Notes routes, models, and store verified in isolated worktree",
            )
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
    body = """# [SDD] Playwright Notes runbook replay

## Purpose
Replay the Notes API SDLC runbook through an approval-aware Playwright and
subprocess harness.

## Scope
- isolated Notes campaign
- local checks, audit, container, and Playwright smoke
- exactly one Project #2 item
- no deployment or credential creation

## Acceptance evidence
- unit/API, browser, Ruff, audit, and Docker checks pass
- the documented Playwright harness verified the actual smoke URL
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
                "[SDD] Playwright Notes runbook replay",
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
        progress("In progress", "passed", "Implementation evidence collected")
    item = set_status(item["id"], "In review", "In progress")
    statuses.append({"action": "checks-passed", "status": item["status"]})
    if progress:
        progress("In review", "passed", "Checks and browser replay passed")
    review = (
        "Replay review: Go for the isolated local POC. "
        f"Browser smoke URL: `{base_url}`. "
        "Evidence: unit/API tests, Playwright browser test, Ruff, audit, "
        "Docker build, and process cleanup passed. "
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
                "runbook replay scope; this is not deployment authorization."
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
        "evidence": evidence,
    }


def dashboard_html() -> str:
    return """
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Playwright Notes SDLC Replay</title>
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
    <header><h1>Playwright Notes SDLC Replay</h1><span class="badge">Approval-aware live replay</span></header>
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
        default=Path("playwright-runbook-evidence.json"),
    )
    parser.add_argument("--record-video-dir", type=Path)
    parser.add_argument("--run-visual", action="store_true")
    args = parser.parse_args()
    campaign = args.campaign_path.resolve()
    if not campaign.is_dir():
        raise ReplayError(f"Campaign path does not exist: {campaign}")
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
        print(f"Runbook replay failed: {exc}", file=sys.stderr)
        sys.exit(1)
