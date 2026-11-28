import copy

import pytest

from automation.kanban_github import GitHubError
from automation.kanban_policy import plan_revision
from automation.kanban_sync import (
    checks_passed,
    finalize,
    marker,
    process_item,
    review_revision,
)


class FakeGitHub:
    def __init__(self):
        self.sha = "a" * 40
        self.pr = {
            "number": 7,
            "state": "OPEN",
            "isDraft": False,
            "headRefOid": self.sha,
            "baseRefName": "master",
            "baseRefOid": "b" * 40,
            "baseRepository": {"nameWithOwner": "jeff-gitcode/crewai-demo"},
            "commits": {
                "nodes": [
                    {
                        "commit": {
                            "oid": self.sha,
                            "statusCheckRollup": {"state": "SUCCESS"},
                        }
                    }
                ]
            },
        }
        connection = {"pageInfo": {"hasNextPage": False}, "nodes": []}
        self.issue = {
            "__typename": "Issue",
            "id": "issue-id",
            "number": 3,
            "title": "Feature",
            "body": "Approved plan",
            "state": "OPEN",
            "repository": {"nameWithOwner": "jeff-gitcode/crewai-demo"},
            "labels": {**connection, "nodes": [{"name": "sdlc-automation"}]},
            "assignedActors": {**connection, "nodes": [{"login": "teammate"}]},
            "closedByPullRequestsReferences": {**connection, "nodes": [self.pr]},
        }
        self.item = {
            "id": "item-id",
            "isArchived": False,
            "project": {"id": "project-id"},
            "content": self.issue,
            "fieldValueByName": {"name": "Ready"},
        }
        self.project = {
            "id": "project-id",
            "field": {
                "id": "field-id",
                "options": [
                    {"id": name, "name": name}
                    for name in ("Ready", "In progress", "In review", "Done")
                ],
            },
        }
        self.comments = [
            self.comment(
                f"/sdlc approve-implementation sha256:{plan_revision('Feature', 'Approved plan')}",
                "maintainer",
            )
        ]
        self.posts = []
        self.permission = "write"
        self.fail_assignment = False
        self.after_claim = None
        self.check_app = "github-actions"

    @staticmethod
    def comment(body, author="jeff-gitcode"):
        return {
            "body": body,
            "user": {"login": author, "type": "User"},
            "created_at": "2026-01-01T00:00:00Z",
            "updated_at": "2026-01-01T00:00:00Z",
        }

    def graphql(self, query, **variables):
        if "updateProjectV2ItemFieldValue" in query:
            self.item["fieldValueByName"]["name"] = variables["option"]
            return {
                "updateProjectV2ItemFieldValue": {"projectV2Item": {"id": "item-id"}}
            }
        return {"node": copy.deepcopy(self.item)}

    def pages(self, endpoint):
        return copy.deepcopy(self.comments)

    def get(self, endpoint):
        if "/collaborators/" in endpoint:
            return {"permission": self.permission}
        if "/check-runs" in endpoint:
            return {
                "total_count": 1,
                "check_runs": [
                    {
                        "id": 55,
                        "name": "verify",
                        "status": "completed",
                        "conclusion": "success",
                        "app": {"slug": self.check_app},
                        "details_url": (
                            "https://github.com/jeff-gitcode/crewai-demo/actions/runs/99/job/5"
                        ),
                    }
                ],
            }
        if "/actions/workflows/" in endpoint:
            return {"id": 42}
        if "/contents/" in endpoint:
            return {"sha": "trusted-workflow"}
        if "/actions/runs/" in endpoint:
            return {
                "workflow_id": 42,
                "head_sha": self.sha,
                "event": "pull_request",
                "status": "completed",
                "conclusion": "success",
                "pull_requests": [
                    {
                        "number": 7,
                        "base": {"ref": "master", "sha": "b" * 40},
                        "head": {"sha": self.sha},
                    }
                ],
            }
        raise AssertionError(endpoint)

    def post(self, endpoint, payload):
        self.posts.append((endpoint, payload))
        if endpoint.endswith("/comments"):
            self.comments.append(self.comment(payload["body"]))
            if self.after_claim and "sdlc-automation:v1 implement" in payload["body"]:
                self.after_claim()
        elif endpoint.endswith("/assignees"):
            if self.fail_assignment:
                raise GitHubError("Ambiguous assignment failure")
            self.issue["assignedActors"]["nodes"].append({"login": "copilot-swe-agent"})
        return {}


def test_ready_assigns_once_preserves_other_assignees_and_moves_card():
    gh = FakeGitHub()
    process_item(gh, gh.project, "item-id")
    assert gh.item["fieldValueByName"]["name"] == "In progress"
    assert gh.issue["assignedActors"]["nodes"] == [
        {"login": "teammate"},
        {"login": "copilot-swe-agent"},
    ]
    assert "sdlc-automation:v1 implement" in gh.posts[0][1]["body"]
    gh.item["fieldValueByName"]["name"] = "Ready"
    with pytest.raises(GitHubError, match="claim already exists"):
        process_item(gh, gh.project, "item-id")
    assert sum(endpoint.endswith("/assignees") for endpoint, _ in gh.posts) == 1


def test_changed_status_after_claim_does_not_assign():
    gh = FakeGitHub()
    gh.after_claim = lambda: gh.item["fieldValueByName"].update(name="Backlog")
    with pytest.raises(GitHubError, match="Status or plan changed"):
        process_item(gh, gh.project, "item-id")
    assert all(not endpoint.endswith("/assignees") for endpoint, _ in gh.posts)
    assert gh.item["fieldValueByName"]["name"] == "Backlog"


def test_ambiguous_assignment_failure_blocks_duplicate_retry():
    gh = FakeGitHub()
    gh.fail_assignment = True
    with pytest.raises(GitHubError, match="Ambiguous"):
        process_item(gh, gh.project, "item-id")
    with pytest.raises(GitHubError, match="claim already exists"):
        process_item(gh, gh.project, "item-id")
    assert sum(endpoint.endswith("/assignees") for endpoint, _ in gh.posts) == 1


def test_untrusted_or_stale_approval_does_not_dispatch():
    gh = FakeGitHub()
    gh.permission = "read"
    process_item(gh, gh.project, "item-id")
    assert not gh.posts
    gh.permission = "write"
    gh.issue["body"] = "Changed plan"
    process_item(gh, gh.project, "item-id")
    assert not gh.posts


def test_in_progress_requires_authentic_ci_and_moves_to_review():
    gh = FakeGitHub()
    gh.item["fieldValueByName"]["name"] = "In progress"
    gh.check_app = "other-app"
    assert not checks_passed(gh, gh.pr)
    process_item(gh, gh.project, "item-id")
    assert gh.item["fieldValueByName"]["name"] == "In progress"
    gh.check_app = "github-actions"
    process_item(gh, gh.project, "item-id")
    assert gh.item["fieldValueByName"]["name"] == "In review"


def test_in_progress_waits_for_copilot_to_open_a_pull_request():
    gh = FakeGitHub()
    gh.item["fieldValueByName"]["name"] = "In progress"
    gh.issue["closedByPullRequestsReferences"]["nodes"] = []
    process_item(gh, gh.project, "item-id")
    assert gh.item["fieldValueByName"]["name"] == "In progress"
    assert not gh.posts


def test_draft_pull_request_never_advances_or_dispatches():
    gh = FakeGitHub()
    gh.pr["isDraft"] = True
    gh.item["fieldValueByName"]["name"] = "In progress"
    process_item(gh, gh.project, "item-id")
    gh.item["fieldValueByName"]["name"] = "In review"
    process_item(gh, gh.project, "item-id")
    assert gh.item["fieldValueByName"]["name"] == "In review"
    assert not gh.posts


def test_review_claim_and_finalize_go_only_once():
    gh = FakeGitHub()
    gh.item["fieldValueByName"]["name"] = "In review"
    task = process_item(gh, gh.project, "item-id")
    assert task["pr"]["headRefOid"] == gh.sha
    assert gh.comments[-1]["body"] == marker("review", review_revision(gh.issue, gh.pr))
    report = '{"decision":"Go","evidence":["CI and plan checked"],"findings":[]}'
    finalize(gh, gh.project, task, report)
    assert gh.item["fieldValueByName"]["name"] == "Done"
    with pytest.raises(GitHubError, match="inputs changed"):
        finalize(gh, gh.project, task, report)


def test_review_revision_change_and_multiple_prs_fail_closed():
    gh = FakeGitHub()
    gh.item["fieldValueByName"]["name"] = "In review"
    task = process_item(gh, gh.project, "item-id")
    gh.issue["closedByPullRequestsReferences"]["nodes"][0]["headRefOid"] = "b" * 40
    with pytest.raises(GitHubError, match="inputs changed"):
        finalize(
            gh,
            gh.project,
            task,
            '{"decision":"Go","evidence":["checked"],"findings":[]}',
        )
    assert gh.item["fieldValueByName"]["name"] == "In review"
    gh = FakeGitHub()
    gh.item["fieldValueByName"]["name"] = "In review"
    gh.issue["closedByPullRequestsReferences"]["nodes"].append(copy.deepcopy(gh.pr))
    with pytest.raises(GitHubError, match="exactly one"):
        process_item(gh, gh.project, "item-id")
    assert not gh.posts


def test_closed_historical_pr_does_not_block_current_pr():
    gh = FakeGitHub()
    historical = copy.deepcopy(gh.pr)
    historical["state"] = "CLOSED"
    historical["headRefOid"] = "c" * 40
    gh.issue["closedByPullRequestsReferences"]["nodes"].insert(0, historical)
    gh.item["fieldValueByName"]["name"] = "In progress"
    process_item(gh, gh.project, "item-id")
    assert gh.item["fieldValueByName"]["name"] == "In review"


def test_ci_run_for_another_pr_does_not_advance():
    gh = FakeGitHub()
    gh.get_run_pull_requests = []
    original = gh.get

    def get(endpoint):
        response = original(endpoint)
        if "/actions/runs/" in endpoint:
            response["pull_requests"] = []
        return response

    gh.get = get
    gh.item["fieldValueByName"]["name"] = "In progress"
    process_item(gh, gh.project, "item-id")
    assert gh.item["fieldValueByName"]["name"] == "In progress"


def test_conditional_review_stays_in_review_and_is_not_repeated():
    gh = FakeGitHub()
    gh.item["fieldValueByName"]["name"] = "In review"
    task = process_item(gh, gh.project, "item-id")
    report = (
        '{"decision":"Conditional Go","evidence":["CI"],"findings":["Missing test"]}'
    )
    finalize(gh, gh.project, task, report)
    post_count = len(gh.posts)
    assert gh.item["fieldValueByName"]["name"] == "In review"
    assert process_item(gh, gh.project, "item-id") is None
    assert len(gh.posts) == post_count


def test_forged_claim_does_not_block_an_approved_issue():
    gh = FakeGitHub()
    revision = plan_revision(gh.issue["title"], gh.issue["body"])
    gh.comments.append(gh.comment(marker("implement", revision), author="outsider"))
    process_item(gh, gh.project, "item-id")
    assert gh.item["fieldValueByName"]["name"] == "In progress"
