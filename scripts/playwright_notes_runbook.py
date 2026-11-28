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
from pathlib import Path
from typing import Any

from playwright.sync_api import sync_playwright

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


def browser_smoke(base_url: str) -> dict[str, str]:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(f"{base_url}/docs")
        page.get_by_role("heading", name="Notes API").wait_for()
        result = {
            "url": page.url,
            "title": page.title(),
            "openapi": page.locator("body").get_by_text("/openapi.json").inner_text()
            if page.locator("body").get_by_text("/openapi.json").count()
            else "loaded",
        }
        browser.close()
        return result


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


def local_replay(campaign: Path) -> tuple[dict[str, Any], str]:
    evidence: dict[str, Any] = {}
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
        evidence[name] = run(command, campaign, timeout=600)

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
    evidence["docker"] = run(
        ["docker", "build", "-t", "notes-runbook-replay", "."],
        campaign,
        timeout=600,
    )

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
        evidence["browser_smoke"] = browser_smoke(base_url)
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
    evidence: dict[str, Any], base_url: str, resume_issue_url: str | None = None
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
    item = project_item(issue_url)
    issue_number = issue_url.rsplit("/", 1)[-1]
    statuses = [{"action": "initial", "status": item["status"]}]
    if item["status"] != "Backlog":
        item = set_status(item["id"], "Backlog", item["status"])
        statuses.append({"action": "normalize-backlog", "status": item["status"]})
    item = set_status(item["id"], "Ready", "Backlog")
    statuses.append({"action": "plan-approved", "status": item["status"]})
    item = set_status(item["id"], "In progress", "Ready")
    statuses.append({"action": "implementation-started", "status": item["status"]})
    item = set_status(item["id"], "In review", "In progress")
    statuses.append({"action": "checks-passed", "status": item["status"]})
    review = (
        "Replay review: Go for the isolated local POC. "
        f"Browser smoke URL: `{base_url}`. "
        "Evidence: unit/API tests, Playwright browser test, Ruff, audit, "
        "Docker build, and process cleanup passed. "
        "Deployment and credential creation remain out of scope."
    )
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
    return {
        "issue_url": issue_url,
        "issue_number": issue_number,
        "item_added": item_added,
        "item_id": item["id"],
        "statuses": statuses,
        "final_status": item["status"],
        "evidence": evidence,
    }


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
    args = parser.parse_args()
    campaign = args.campaign_path.resolve()
    if not campaign.is_dir():
        raise ReplayError(f"Campaign path does not exist: {campaign}")
    if args.execute_kanban and args.approval != APPROVAL:
        raise ReplayError(f"Kanban execution requires exact approval: {APPROVAL}")

    evidence, base_url = local_replay(campaign)
    report: dict[str, Any] = {
        "approval": args.approval,
        "campaign_path": str(campaign),
        "base_url": base_url,
        "local_evidence": evidence,
    }
    if args.execute_kanban:
        report["kanban"] = create_kanban_campaign(
            evidence, base_url, args.resume_issue_url
        )
    args.evidence_output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ReplayError, OSError, subprocess.TimeoutExpired) as exc:
        print(f"Runbook replay failed: {exc}", file=sys.stderr)
        sys.exit(1)
