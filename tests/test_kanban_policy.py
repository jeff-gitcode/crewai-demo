from automation.kanban_policy import Approval, PullRequest, decide, plan_revision


def decision(**overrides):
    arguments = {
        "status": "Ready",
        "labels": {"sdlc-automation"},
        "title": "Feature",
        "body": "Complete implementation plan",
        "approvals": [],
        "open_pull_requests": [],
    }
    arguments.update(overrides)
    return decide(**arguments)


def approval(title="Feature", plan_body="Complete implementation plan", **overrides):
    arguments = {
        "body": f"/sdlc approve-implementation sha256:{plan_revision(title, plan_body)}",
        "author_type": "User",
        "permission": "maintain",
        "created_at": "2026-01-01T00:00:00Z",
        "updated_at": "2026-01-01T00:00:00Z",
    }
    arguments.update(overrides)
    return Approval(**arguments)


def test_ready_requires_unedited_current_maintainer_approval():
    assert decision(approvals=[approval()]).action == "implement"
    assert decision(body="Changed plan", approvals=[approval()]).action == "blocked"
    assert decision(title="Changed title", approvals=[approval()]).action == "blocked"
    assert decision(body="", approvals=[approval(plan_body="")]).action == "blocked"
    assert decision(approvals=[approval(permission="read")]).action == "blocked"
    assert decision(approvals=[approval(author_type="Bot")]).action == "blocked"
    assert (
        decision(approvals=[approval(updated_at="2026-01-02T00:00:00Z")]).action
        == "blocked"
    )


def test_ready_does_not_accept_embedded_or_partial_approval():
    comment = approval()
    assert (
        decision(approvals=[approval(body=f"Please {comment.body}")]).action
        == "blocked"
    )
    assert decision().action == "blocked"


def test_only_enrolled_actionable_cards_are_selected():
    assert decision(labels=set(), approvals=[approval()]).action == "ignore"
    for status in ("Backlog", "In progress", "Done", ""):
        assert decision(status=status, approvals=[approval()]).action == "ignore"


def test_review_requires_one_valid_linked_pull_request():
    pr = PullRequest(7, "a" * 40)
    assert decision(status="In review", open_pull_requests=[pr]).revision == "a" * 40
    assert decision(status="In review", open_pull_requests=[]).action == "blocked"
    assert decision(status="In review", open_pull_requests=[pr, pr]).action == "blocked"
    assert (
        decision(
            status="In review", open_pull_requests=[PullRequest(7, "not-a-sha")]
        ).action
        == "blocked"
    )
