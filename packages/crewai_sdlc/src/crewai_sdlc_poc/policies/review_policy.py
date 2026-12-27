from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any, Literal

from crewai_sdlc_poc.policies.retry_policy import MAX_REPAIR_ATTEMPTS, can_repair


@dataclass(frozen=True)
class ReviewDecision:
    action: Literal["repair", "complete", "escalate"]
    blocking: bool
    evidence: str = ""
    retry_count: int = 0


def _value(finding: Any, name: str, default: Any = "") -> Any:
    if isinstance(finding, dict):
        return finding.get(name, default)
    return getattr(finding, name, default)


def classify_finding_severity(finding: Any) -> str:
    """Normalize review severities; critical and blocking findings stop the workflow."""
    severity = str(_value(finding, "severity", "")).strip().lower()
    if severity in {"critical", "blocking", "blocker"}:
        return "blocking"
    if severity in {"major", "minor"}:
        return severity
    return "minor"


def blocking_findings(findings: Iterable[Any]) -> list[Any]:
    return [finding for finding in findings if classify_finding_severity(finding) == "blocking"]


def is_blocking_finding(finding: Any) -> bool:
    return classify_finding_severity(finding) == "blocking"


def classify_severity(finding: Any) -> str:
    return classify_finding_severity(finding)


def review_evidence(findings: Iterable[Any]) -> str:
    evidence = []
    for finding in findings:
        location = _value(finding, "location", "unknown")
        description = _value(finding, "description", "")
        evidence.append(f"[{classify_finding_severity(finding)}] {location}: {description}")
    return "\n".join(evidence)


def decide_review(findings: Iterable[Any], retry_count: int) -> ReviewDecision:
    """Return a deterministic clean, repair, or escalation decision for review findings."""
    findings = list(findings)
    blocking = blocking_findings(findings)
    if not blocking:
        return ReviewDecision(action="complete", blocking=False, retry_count=retry_count)

    evidence = review_evidence(blocking)
    if can_repair(retry_count) and retry_count < MAX_REPAIR_ATTEMPTS:
        return ReviewDecision(
            action="repair",
            blocking=True,
            evidence=evidence,
            retry_count=retry_count,
        )
    return ReviewDecision(
        action="escalate",
        blocking=True,
        evidence=evidence,
        retry_count=retry_count,
    )


def review_decision(findings: Iterable[Any], retry_count: int) -> ReviewDecision:
    return decide_review(findings, retry_count)
