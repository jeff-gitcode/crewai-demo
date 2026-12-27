from crewai_sdlc_poc.cli import build_approval_evidence
from crewai_sdlc_poc.state import WorkflowState


def test_architecture_approval_evidence_includes_artifacts_tests_and_review():
    state = WorkflowState(workflow_id="approval-evidence")
    state.artifact_paths = {
        "requirements": "requirements.md",
        "design": "design.md",
        "implementation:main.py": "app/main.py",
        "tests:test_main.py": "app/test_main.py",
    }
    state.test_results = {
        "passed": True,
        "readiness_passed": True,
        "checks": [{"name": "pytest", "passed": True}],
    }
    state.review_result = {
        "blocking": False,
        "findings": [{"severity": "minor", "title": "Add one test"}],
    }

    evidence = build_approval_evidence(state)

    assert evidence["artifacts"]["requirements"] == "requirements.md"
    assert evidence["artifacts"]["design"] == "design.md"
    assert evidence["test_results"]["passed"] is True
    assert evidence["review_result"]["blocking"] is False
