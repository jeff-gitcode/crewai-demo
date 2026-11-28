"""Fail-closed decisions for the SDLC project automation."""

import hashlib
import json
from dataclasses import dataclass
from typing import Literal

ENROLLMENT_LABEL = "sdlc-automation"
AUTHORIZED_PERMISSIONS = frozenset({"admin", "maintain", "write"})


@dataclass(frozen=True)
class Approval:
    body: str
    author_type: str
    permission: str
    created_at: str
    updated_at: str


@dataclass(frozen=True)
class PullRequest:
    number: int
    head_sha: str


@dataclass(frozen=True)
class Decision:
    action: Literal["ignore", "blocked", "implement", "review"]
    reason: str
    revision: str | None = None


def plan_revision(title: str, body: str) -> str:
    """Hash the exact issue title and body, where the complete plan must reside."""
    plan = json.dumps([title, body], ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(plan.encode("utf-8")).hexdigest()


def approved(approval: Approval, revision: str) -> bool:
    return (
        approval.author_type == "User"
        and approval.permission in AUTHORIZED_PERMISSIONS
        and approval.created_at == approval.updated_at
        and approval.body.strip() == f"/sdlc approve-implementation sha256:{revision}"
    )


def decide(
    *,
    status: str,
    labels: set[str],
    title: str,
    body: str,
    approvals: list[Approval],
    open_pull_requests: list[PullRequest],
) -> Decision:
    if ENROLLMENT_LABEL not in labels or status not in {"Ready", "In review"}:
        return Decision("ignore", "Not enrolled or no action for this status")

    if status == "Ready":
        revision = plan_revision(title, body)
        if not title.strip() or not body.strip():
            return Decision("blocked", "Issue title and plan are required", revision)
        if not any(approved(approval, revision) for approval in approvals):
            return Decision("blocked", "Missing current maintainer approval", revision)
        return Decision("implement", "Approved plan", revision)

    if len(open_pull_requests) != 1:
        return Decision("blocked", "Expected exactly one linked open pull request")
    pull_request = open_pull_requests[0]
    if (
        pull_request.number <= 0
        or len(pull_request.head_sha) != 40
        or any(c not in "0123456789abcdef" for c in pull_request.head_sha)
    ):
        return Decision("blocked", "Invalid pull request revision")
    return Decision("review", "Single linked open pull request", pull_request.head_sha)
