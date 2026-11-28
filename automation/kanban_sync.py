"""Poll project 2 and dispatch explicitly enrolled SDLC work."""

import argparse
import json
import os
import re
import sys
from typing import Any

from automation.kanban_github import GitHub, GitHubError
from automation.kanban_policy import Approval, PullRequest, decide, plan_revision
from automation.kanban_review import parse_report, render_report

OWNER = "jeff-gitcode"
REPOSITORY = "jeff-gitcode/crewai-demo"
REPO_API = f"repos/{REPOSITORY}"
LABEL = "sdlc-automation"

PROJECT_QUERY = """
query($cursor:String) {
  user(login:"jeff-gitcode") {
    projectV2(number:2) {
      id
      field(name:"Status") {
        ... on ProjectV2SingleSelectField { id options { id name } }
      }
      items(first:100,after:$cursor) {
        pageInfo { hasNextPage endCursor }
        nodes {
          id isArchived
          content { __typename ... on Issue { number state repository { nameWithOwner } } }
          fieldValueByName(name:"Status") {
            ... on ProjectV2ItemFieldSingleSelectValue { name }
          }
        }
      }
    }
  }
}
"""

ITEM_QUERY = """
query($id:ID!) {
  node(id:$id) {
    ... on ProjectV2Item {
      id isArchived project { id }
      fieldValueByName(name:"Status") {
        ... on ProjectV2ItemFieldSingleSelectValue { name }
      }
      content {
        __typename
        ... on Issue {
          id number title body state
          repository { nameWithOwner }
          labels(first:100) { pageInfo { hasNextPage } nodes { name } }
          assignedActors(first:100) {
            pageInfo { hasNextPage }
            nodes { ... on User { login } ... on Bot { login } }
          }
          closedByPullRequestsReferences(first:100) {
            pageInfo { hasNextPage }
            nodes {
              number state isDraft headRefOid baseRefName baseRefOid baseRepository { nameWithOwner }
              commits(last:1) { nodes { commit { oid statusCheckRollup { state } } } }
            }
          }
        }
      }
    }
  }
}
"""

UPDATE_STATUS = """
mutation($project:ID!,$item:ID!,$field:ID!,$option:String!) {
  updateProjectV2ItemFieldValue(input:{
    projectId:$project itemId:$item fieldId:$field
    value:{singleSelectOptionId:$option}
  }) { projectV2Item { id } }
}
"""


def project_items(gh: GitHub) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    cursor = None
    items: list[dict[str, Any]] = []
    project = None
    while True:
        user = gh.graphql(PROJECT_QUERY, cursor=cursor).get("user")
        current = user and user.get("projectV2")
        if not current or not current.get("field"):
            raise GitHubError("Project 2 or its Status field is unavailable")
        if project is None:
            project = {"id": current["id"], "field": current["field"]}
        elif project["id"] != current["id"] or project["field"] != current["field"]:
            raise GitHubError("Project changed while paging")
        page = current["items"]
        items.extend(page["nodes"])
        if not page["pageInfo"]["hasNextPage"]:
            return project, items
        cursor = page["pageInfo"]["endCursor"]
        if not cursor:
            raise GitHubError("Project pagination returned no cursor")


def snapshot(gh: GitHub, item_id: str, project_id: str) -> dict[str, Any]:
    item = gh.graphql(ITEM_QUERY, id=item_id).get("node")
    if not item or item.get("isArchived") or item["project"]["id"] != project_id:
        raise GitHubError(
            "Project item is missing, archived, or in a different project"
        )
    issue = item.get("content")
    if (
        not issue
        or issue.get("__typename") != "Issue"
        or issue["repository"]["nameWithOwner"].lower() != REPOSITORY.lower()
        or issue["state"] != "OPEN"
    ):
        raise GitHubError(
            "Project item is not an open issue in the selected repository"
        )
    for connection in ("labels", "assignedActors", "closedByPullRequestsReferences"):
        if issue[connection]["pageInfo"]["hasNextPage"]:
            raise GitHubError(f"Issue {connection} exceeds the safe query limit")
    return item


def status(item: dict[str, Any]) -> str | None:
    value = item.get("fieldValueByName")
    return value.get("name") if value else None


def labels(issue: dict[str, Any]) -> set[str]:
    return {entry["name"] for entry in issue["labels"]["nodes"]}


def issue_comments(gh: GitHub, issue_number: int) -> list[dict[str, Any]]:
    return gh.pages(f"{REPO_API}/issues/{issue_number}/comments?per_page=100")


def has_approval(
    gh: GitHub, issue: dict[str, Any], comments: list[dict[str, Any]]
) -> bool:
    revision = plan_revision(issue["title"], issue["body"])
    expected = f"/sdlc approve-implementation sha256:{revision}"
    approvals = []
    for comment in comments:
        if comment["body"].strip() != expected or comment["user"]["type"] != "User":
            continue
        login = comment["user"]["login"]
        permission = gh.get(f"{REPO_API}/collaborators/{login}/permission")[
            "permission"
        ]
        approvals.append(
            Approval(
                comment["body"],
                comment["user"]["type"],
                permission,
                comment["created_at"],
                comment["updated_at"],
            )
        )
    return (
        decide(
            status="Ready",
            labels=labels(issue),
            title=issue["title"],
            body=issue["body"],
            approvals=approvals,
            open_pull_requests=[],
        ).action
        == "implement"
    )


def linked_pr(issue: dict[str, Any]) -> dict[str, Any]:
    prs = [
        pr
        for pr in issue["closedByPullRequestsReferences"]["nodes"]
        if pr["state"] == "OPEN"
    ]
    result = decide(
        status="In review",
        labels=labels(issue),
        title=issue["title"],
        body=issue["body"],
        approvals=[],
        open_pull_requests=[PullRequest(pr["number"], pr["headRefOid"]) for pr in prs],
    )
    if result.action != "review":
        raise GitHubError(result.reason)
    pr = prs[0]
    if (
        pr["state"] != "OPEN"
        or pr["isDraft"]
        or pr["baseRepository"]["nameWithOwner"].lower() != REPOSITORY
        or pr["baseRefName"] != "master"
        or len(pr["baseRefOid"]) != 40
        or any(c not in "0123456789abcdef" for c in pr["baseRefOid"])
    ):
        raise GitHubError("Linked pull request does not target the selected repository")
    return pr


def verified_ci_run(gh: GitHub, pr: dict[str, Any]) -> tuple[int, int] | None:
    commits = pr["commits"]["nodes"]
    if len(commits) != 1 or commits[0]["commit"]["oid"] != pr["headRefOid"]:
        return None
    rollup = commits[0]["commit"]["statusCheckRollup"]
    if not rollup or rollup["state"] != "SUCCESS":
        return None
    response = gh.get(f"{REPO_API}/commits/{pr['headRefOid']}/check-runs?per_page=100")
    if response["total_count"] > 100:
        raise GitHubError("Too many check runs to verify safely")
    workflow = gh.get(f"{REPO_API}/actions/workflows/ci.yml")
    head_workflow = gh.get(
        f"{REPO_API}/contents/.github/workflows/ci.yml?ref={pr['headRefOid']}"
    )
    base_workflow = gh.get(f"{REPO_API}/contents/.github/workflows/ci.yml?ref=master")
    if head_workflow["sha"] != base_workflow["sha"]:
        raise GitHubError(
            "CI workflow changed in the pull request; manual review required"
        )
    pattern = re.compile(
        r"^https://github\.com/jeff-gitcode/crewai-demo/actions/runs/(\d+)/job/\d+$"
    )
    for check in response["check_runs"]:
        if (
            check["name"] != "verify"
            or check["status"] != "completed"
            or check["conclusion"] != "success"
            or check["app"]["slug"] != "github-actions"
        ):
            continue
        match = pattern.fullmatch(check["details_url"] or "")
        if not match:
            continue
        run = gh.get(f"{REPO_API}/actions/runs/{match.group(1)}")
        if (
            run["workflow_id"] == workflow["id"]
            and run["head_sha"] == pr["headRefOid"]
            and run["event"] == "pull_request"
            and run["status"] == "completed"
            and run["conclusion"] == "success"
        ):
            associated = run.get("pull_requests") or []
            if any(
                entry["number"] == pr["number"]
                and entry["base"]["ref"] == pr["baseRefName"]
                and entry["base"]["sha"] == pr["baseRefOid"]
                and entry["head"]["sha"] == pr["headRefOid"]
                for entry in associated
            ):
                return int(match.group(1)), check["id"]
    return None


def checks_passed(gh: GitHub, pr: dict[str, Any]) -> bool:
    return verified_ci_run(gh, pr) is not None


def marker(stage: str, revision: str) -> str:
    return f"<!-- sdlc-automation:v1 {stage} {revision} -->"


def review_revision(issue: dict[str, Any], pr: dict[str, Any]) -> str:
    plan = plan_revision(issue["title"], issue["body"])
    return f"{pr['number']}:{pr['baseRefOid']}:{pr['headRefOid']}:{plan}"


def claimed(comments: list[dict[str, Any]], claim: str) -> bool:
    return any(
        comment["user"]["login"].lower() == OWNER
        and comment["user"]["type"] == "User"
        and comment["body"].strip() == claim
        for comment in comments
    )


def update_status(
    gh: GitHub,
    project: dict[str, Any],
    item_id: str,
    expected: str,
    target: str,
    expected_plan: str,
    expected_pr: dict[str, Any] | None = None,
) -> None:
    item = snapshot(gh, item_id, project["id"])
    issue = item["content"]
    if (
        status(item) != expected
        or plan_revision(issue["title"], issue["body"]) != expected_plan
        or not has_approval(gh, issue, issue_comments(gh, issue["number"]))
    ):
        raise GitHubError(
            "Status, plan, approval, or enrollment changed before the board update"
        )
    if expected_pr is not None:
        pr = linked_pr(issue)
        if (
            pr["number"] != expected_pr["number"]
            or pr["headRefOid"] != expected_pr["headRefOid"]
            or pr["baseRefOid"] != expected_pr["baseRefOid"]
            or not checks_passed(gh, pr)
        ):
            raise GitHubError("Pull request or checks changed before the board update")
    options = [
        option for option in project["field"]["options"] if option["name"] == target
    ]
    if len(options) != 1:
        raise GitHubError(f"Project does not have exactly one {target} option")
    gh.graphql(
        UPDATE_STATUS,
        project=project["id"],
        item=item_id,
        field=project["field"]["id"],
        option=options[0]["id"],
    )
    if status(snapshot(gh, item_id, project["id"])) != target:
        raise GitHubError("Board status update could not be verified")


def current_ready(
    gh: GitHub, project: dict[str, Any], item_id: str, revision: str
) -> dict[str, Any]:
    item = snapshot(gh, item_id, project["id"])
    issue = item["content"]
    if (
        status(item) != "Ready"
        or plan_revision(issue["title"], issue["body"]) != revision
    ):
        raise GitHubError("Status or plan changed before assignment")
    if not has_approval(gh, issue, issue_comments(gh, issue["number"])):
        raise GitHubError("Approval or enrollment changed before assignment")
    return issue


def process_item(
    gh: GitHub, project: dict[str, Any], item_id: str
) -> dict[str, Any] | None:
    item = snapshot(gh, item_id, project["id"])
    issue = item["content"]
    current = status(item)
    if LABEL not in labels(issue) or current not in {
        "Ready",
        "In progress",
        "In review",
    }:
        return
    comments = issue_comments(gh, issue["number"])
    if not has_approval(gh, issue, comments):
        print(f"Issue #{issue['number']}: waiting for current plan approval")
        return

    if current == "Ready":
        revision = plan_revision(issue["title"], issue["body"])
        claim = marker("implement", revision)
        if claimed(comments, claim):
            raise GitHubError(
                "Implementation claim already exists; reconcile it manually"
            )
        if any(
            "copilot-swe-agent" in a.get("login", "")
            for a in issue["assignedActors"]["nodes"]
        ):
            raise GitHubError(
                "Copilot is already assigned; reconcile existing work manually"
            )
        current_ready(gh, project, item_id, revision)
        gh.post(f"{REPO_API}/issues/{issue['number']}/comments", {"body": claim})
        current_ready(gh, project, item_id, revision)
        gh.post(
            f"{REPO_API}/issues/{issue['number']}/assignees",
            {"assignees": ["copilot-swe-agent[bot]"]},
        )
        refreshed = current_ready(gh, project, item_id, revision)
        if not any(
            "copilot-swe-agent" in a.get("login", "")
            for a in refreshed["assignedActors"]["nodes"]
        ):
            raise GitHubError("Copilot assignment could not be verified")
        update_status(gh, project, item_id, "Ready", "In progress", revision)
        print(f"Issue #{issue['number']}: Copilot assigned; moved to In progress")
        return

    if (
        current == "In progress"
        and not issue["closedByPullRequestsReferences"]["nodes"]
    ):
        print(f"Issue #{issue['number']}: waiting for a linked pull request")
        return
    prs = [
        pr
        for pr in issue["closedByPullRequestsReferences"]["nodes"]
        if pr["state"] == "OPEN"
    ]
    if len(prs) == 1 and prs[0]["isDraft"]:
        print(f"Issue #{issue['number']}: waiting for the pull request to be ready")
        return
    pr = linked_pr(issue)
    ci_run = verified_ci_run(gh, pr)
    if ci_run is None:
        print(f"Issue #{issue['number']}: waiting for successful current-head checks")
        return
    if current == "In progress":
        update_status(
            gh,
            project,
            item_id,
            "In progress",
            "In review",
            plan_revision(issue["title"], issue["body"]),
            pr,
        )
        print(f"Issue #{issue['number']}: checks passed; moved to In review")
        return

    revision = review_revision(issue, pr)
    claim = marker("review", revision)
    if claimed(comments, marker("review-complete-conditional", revision)):
        print(
            f"Issue #{issue['number']}: review completed without Go; awaiting resolution"
        )
        return
    if claimed(comments, marker("review-complete-go", revision)):
        raise GitHubError(
            "Go review was recorded but board movement needs reconciliation"
        )
    if claimed(comments, claim):
        raise GitHubError("Review claim already exists; reconcile it manually")
    if len(issue["body"].encode("utf-8")) > 50000:
        raise GitHubError("Approved plan exceeds the review input limit")
    gh.post(f"{REPO_API}/issues/{issue['number']}/comments", {"body": claim})
    fresh = snapshot(gh, item_id, project["id"])
    fresh_issue = fresh["content"]
    fresh_pr = linked_pr(fresh_issue)
    if (
        status(fresh) != "In review"
        or plan_revision(fresh_issue["title"], fresh_issue["body"])
        != plan_revision(issue["title"], issue["body"])
        or not has_approval(gh, fresh_issue, issue_comments(gh, issue["number"]))
        or fresh_pr["number"] != pr["number"]
        or fresh_pr["headRefOid"] != pr["headRefOid"]
        or fresh_pr["baseRefOid"] != pr["baseRefOid"]
        or verified_ci_run(gh, fresh_pr) != ci_run
    ):
        raise GitHubError("Review inputs changed after the claim")
    return {
        "project_id": project["id"],
        "item_id": item_id,
        "issue": {
            "number": fresh_issue["number"],
            "title": fresh_issue["title"],
            "body": fresh_issue["body"],
        },
        "pr": {
            "number": fresh_pr["number"],
            "headRefOid": fresh_pr["headRefOid"],
            "baseRefOid": fresh_pr["baseRefOid"],
        },
        "ci_run": ci_run[0],
        "ci_check": ci_run[1],
    }


def finalize(
    gh: GitHub, project: dict[str, Any], task: dict[str, Any], raw_report: str
) -> None:
    report = parse_report(raw_report)
    if task["project_id"] != project["id"]:
        raise GitHubError("Review task belongs to a different project")
    item_id = task["item_id"]
    expected_issue = task["issue"]
    pr = task["pr"]
    revision = review_revision(expected_issue, pr)
    fresh = snapshot(gh, item_id, project["id"])
    final_issue = fresh["content"]
    final_pr = linked_pr(final_issue)
    comments = issue_comments(gh, final_issue["number"])
    if (
        status(fresh) != "In review"
        or final_issue["number"] != expected_issue["number"]
        or plan_revision(final_issue["title"], final_issue["body"])
        != plan_revision(expected_issue["title"], expected_issue["body"])
        or not has_approval(gh, final_issue, comments)
        or not claimed(comments, marker("review", revision))
        or claimed(comments, marker("review-finalizing", revision))
        or final_pr["number"] != pr["number"]
        or final_pr["headRefOid"] != pr["headRefOid"]
        or final_pr["baseRefOid"] != pr["baseRefOid"]
        or verified_ci_run(gh, final_pr) != (task["ci_run"], task["ci_check"])
    ):
        raise GitHubError("Review inputs changed while the agent was running")
    gh.post(
        f"{REPO_API}/issues/{final_issue['number']}/comments",
        {"body": marker("review-finalizing", revision)},
    )
    gh.post(
        f"{REPO_API}/issues/{final_issue['number']}/comments",
        {"body": render_report(report, pr["number"], pr["headRefOid"])},
    )
    complete = (
        "review-complete-go"
        if report["decision"] == "Go"
        else "review-complete-conditional"
    )
    gh.post(
        f"{REPO_API}/issues/{final_issue['number']}/comments",
        {"body": marker(complete, revision)},
    )
    if report["decision"] == "Go":
        update_status(
            gh,
            project,
            item_id,
            "In review",
            "Done",
            plan_revision(final_issue["title"], final_issue["body"]),
            final_pr,
        )
    print(f"Issue #{final_issue['number']}: SDLC review returned {report['decision']}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--probe", action="store_true")
    parser.add_argument("--finalize", action="store_true")
    args = parser.parse_args()
    gh = GitHub(os.environ.get("SDLC_PROJECT_TOKEN", ""))
    if gh.get("user")["login"].lower() != OWNER:
        raise GitHubError("Project token must belong to the configured project owner")
    project, items = project_items(gh)
    if args.finalize:
        finalize(
            gh,
            project,
            json.loads(os.environ["SDLC_REVIEW_TASK"]),
            os.environ["SDLC_REVIEW_REPORT"],
        )
        return 0
    candidates = [
        item
        for item in items
        if not item["isArchived"]
        and item.get("content")
        and item["content"].get("__typename") == "Issue"
        and item["content"]["state"] == "OPEN"
        and item["content"]["repository"]["nameWithOwner"].lower() == REPOSITORY
        and status(item) in {"Ready", "In progress", "In review"}
    ]
    if args.probe:
        needs_review = any(
            status(item) == "In review"
            and LABEL in labels(snapshot(gh, item["id"], project["id"])["content"])
            for item in candidates
        )
        output = os.environ.get("GITHUB_OUTPUT")
        if output:
            with open(output, "a", encoding="utf-8") as target:
                target.write(f"needs_review={'true' if needs_review else 'false'}\n")
        else:
            print(json.dumps({"needs_review": needs_review}))
        return 0
    errors = 0
    for item in [
        candidate for candidate in candidates if status(candidate) != "In review"
    ]:
        try:
            process_item(gh, project, item["id"])
        except GitHubError as exc:
            errors += 1
            print(f"Issue #{item['content']['number']}: {exc}", file=sys.stderr)
    task = None
    for item in [
        candidate for candidate in candidates if status(candidate) == "In review"
    ]:
        try:
            task = process_item(gh, project, item["id"])
        except GitHubError as exc:
            errors += 1
            print(f"Issue #{item['content']['number']}: {exc}", file=sys.stderr)
            continue
        if task:
            break
    output = os.environ.get("GITHUB_OUTPUT")
    if output:
        with open(output, "a", encoding="utf-8") as target:
            target.write(
                f"review_task={json.dumps(task, ensure_ascii=True, separators=(',', ':')) if task else ''}\n"
            )
            target.write(f"error_count={errors}\n")
    elif task:
        print(
            "Review task claimed; run finalization only after the isolated review completes"
        )
    return 0 if output or not errors else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (GitHubError, KeyError, ValueError) as error:
        print(f"SDLC poller failed: {error}", file=sys.stderr)
        sys.exit(1)
