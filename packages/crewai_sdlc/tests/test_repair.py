from crewai_sdlc_poc.policies.retry_policy import (
    MAX_REPAIR_ATTEMPTS,
    RepairDecision,
    can_repair,
    decide_repair,
)
from crewai_sdlc_poc.policies.review_policy import (
    ReviewDecision,
    classify_finding_severity,
    decide_review,
)
from crewai_sdlc_poc.tasks import ReviewFinding, ReviewOutput
from crewai_sdlc_poc.tools.sandbox_tools import SandboxResult


def _result(exit_code: int, stdout: str = "", stderr: str = "") -> SandboxResult:
    return SandboxResult(
        exit_code=exit_code,
        stdout=stdout,
        stderr=stderr,
        duration=0.1,
        timestamp="2026-12-19T19:20:50+11:00",
    )


def test_repair_succeeds_on_attempt_two():
    first = decide_repair(_result(1, stderr="AssertionError: expected 200"), retry_count=0)
    assert first.action == "repair"

    second = decide_repair(_result(0, stdout="1 passed"), retry_count=1)
    assert second.action == "complete"
    assert isinstance(second, RepairDecision)


def test_retry_exhaustion_on_attempt_three():
    assert MAX_REPAIR_ATTEMPTS == 3
    assert can_repair(0)
    assert can_repair(1)
    assert can_repair(2)
    assert not can_repair(3)

    exhausted = decide_repair(_result(1, stdout="pytest output", stderr="boom"), retry_count=3)
    assert exhausted.action == "escalate"
    assert exhausted.retry_count == 3
    assert "pytest output" in exhausted.evidence
    assert "boom" in exhausted.evidence


def test_blocking_review_rejection():
    finding = ReviewFinding(severity="blocking", location="main.py", description="unsafe input")
    decision = decide_review([finding], retry_count=0)

    assert decision.action == "repair"
    assert decision.blocking is True
    assert isinstance(decision, ReviewDecision)
    assert classify_finding_severity(finding) == "blocking"
    assert classify_finding_severity({"severity": "critical", "location": "main.py"}) == "blocking"


def test_critical_only_review_output_is_blocking():
    output = ReviewOutput(
        summary="critical review",
        findings=[
            ReviewFinding(
                severity="critical",
                location="main.py",
                description="remote code execution",
            )
        ],
    )

    assert output.has_blocking_findings is True


def test_escalation_when_review_remains_unresolved():
    finding = ReviewFinding(severity="blocking", location="main.py", description="unsafe input")
    decision = decide_review([finding], retry_count=MAX_REPAIR_ATTEMPTS)

    assert decision.action == "escalate"
    assert decision.blocking is True
    assert "unsafe input" in decision.evidence
