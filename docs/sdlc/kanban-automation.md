# SDLC Kanban automation

The deployed workflow targets only `jeff-gitcode/crewai-demo`, user project
`jeff-gitcode/2`, and its `Status` field. It currently requires the
`SDLC_AUTOMATION_ENABLED` variable to be `true`.
It does not create, delete, or archive issues or cards; use the existing project
and ticket skills for requested CRUD. A schedule is requested every five minutes,
but GitHub Actions can delay or skip scheduled runs.

## What it does

Only open repository issues on project 2 with the `sdlc-automation` label are
eligible. The entire approved implementation plan must be in the issue body.
A repository maintainer with write, maintain, or admin access must post an
unedited comment exactly:

```text
/sdlc approve-implementation sha256:<revision>
```

`<revision>` is the SHA-256 of the current issue title and body as computed by:

```sh
uv run --locked python -c 'from automation.kanban_policy import plan_revision; print(plan_revision("TITLE", "BODY"))'
```

Use the exact title and body, including all newlines. For a real issue, the
following read-only command obtains them without putting the body in the shell
command. Replace `NUMBER` with the selected issue number:

```sh
gh api repos/jeff-gitcode/crewai-demo/issues/NUMBER \
  | uv run --locked python -c 'import json,sys; from automation.kanban_policy import plan_revision; i=json.load(sys.stdin); print(plan_revision(i["title"], i["body"] or ""))'
```

An edited title or body invalidates the approval. Moving an issue to `Ready`
without a current approval does nothing. With approval, the poller adds Copilot
without replacing existing assignees and moves the item to `In progress` after
the assignment is verified. From `In progress`, it waits for exactly one open,
linked, non-draft PR targeting `master` and the successful `verify` job from the
repository's unchanged `ci.yml`; then it moves to `In review`.

An eligible `In review` item starts a separate read-only Copilot CLI SDLC review,
including the plan, immutable base/head diff, source, trusted skill instructions,
CI logs, warnings, and check annotations. The reviewer receives no project-write token, cannot run
shell commands or edit files, and treats issue, PR and CI output as untrusted.
It publishes the review to the issue. Only a `Go` with no unresolved findings
and revalidated inputs moves the item to `Done`. Conditional Go and No-Go
remain in `In review`; a new plan approval or PR/base revision is required for
another automatic review. `Done` does not mean deployed or user-accepted.

The review is AI-generated: it can miss defects or be influenced by untrusted
content. A `Go` is not a substitute for human oversight or POC acceptance.
The workflow intentionally refuses ambiguous links, stale approvals, changed CI
workflow files, large inputs, missing CI evidence, and changed inputs. GitHub
does not provide an atomic compare-and-swap between a project status check and
the subsequent mutation, so a concurrent human move can still race an update.

## Separate activation approval required

Do not paste tokens into chat, issue comments, or repository files. A repository
administrator can configure the following in **Settings > Secrets and
variables > Actions** only after activation is approved:

1. `SDLC_PROJECT_TOKEN`: a classic personal access token belonging to
   `jeff-gitcode`, with `project` and `repo` scopes. It reads and changes the
   user-owned project, comments on issues, and assigns Copilot. This token has
   broad account access; use a limited lifetime, review its privileges and
   rotate it. Copilot cloud agent must be enabled for the repository.
2. `SDLC_COPILOT_TOKEN`: a separate user-owned fine-grained personal access
   token with the **Copilot Requests** account permission and an eligible
   Copilot subscription. Classic tokens cannot authenticate Copilot CLI.
3. Repository variable `SDLC_AUTOMATION_ENABLED` set to `true`.

The workflow is reviewed and merged into `master`; scheduled workflows run from
the default branch. The `sdlc-automation` label and kill-switch variable exist.
The live POC verified `Ready -> In progress`, Copilot assignment, and a
nonduplicating second poll using disposable issue #3. The `In review` and
review-publication path still requires its own live verification. GitHub
repository writers can modify workflows that access repository secrets;
restrict write access and protect `master` accordingly. The POC initially used
the current interactive OAuth token for both secret names; replace it with two
dedicated least-privilege tokens before permanent operation.

For additional activation or path changes, use a deliberately selected
disposable issue and watch the **SDLC Kanban automation** workflow and its
issue comments. Do not treat the completed assignment POC as proof of CI
detection, review publication, or the review-driven `Done` transition.

## Failures and recovery

Runs are serialized. Before dispatching work the poller writes an owner-authored
claim comment keyed to the approved plan or review revision. It does not retry
an ambiguous dispatch automatically. A failed or interrupted run may therefore
leave a claim that needs manual reconciliation; the workflow reports the error
instead of starting duplicate work. A separate failure job reports blocked
items without preventing unrelated reviews from running.

Inspect the workflow log, issue assignment, Copilot session, report, PR revision,
and current board status before taking action. Once it is confirmed that no
work is still running and a retry is safe, an authorized owner may remove the
specific stale claim and any related `review-finalizing` or completion markers.
Never remove unrelated comments. If the run succeeded but only a status update
failed, prefer verifying the evidence and moving that specific card manually.
Do not automatically repeat completed agent work.

## Verification

```sh
uv run --locked pytest -q
uv run --locked ruff check app automation tests
uv run --locked ruff format --check app automation tests
```

Local tests use mocked GitHub mutations; separate evidence records the live
`Ready -> In progress` POC but not the `In review -> Done` path. If installed,
`actionlint` can also validate both workflows.
