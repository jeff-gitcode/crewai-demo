---
name: jeff-sdlc-orchestrator-skill
description: Use whenever Jeff asks to run, resume, explain, inspect, or choose the next stage of an SDLC workflow; use it for feature lifecycle commands, approval gates, staged discovery/specification/planning/backlog/implementation/testing/CI/review/deployment, checkpoint recovery, SDD backlog progression, or GitHub Kanban/manual-card synchronization. Preserve artifacts, distinguish read-only questions from execution requests, and verify each consequential action.
---

# Jeff SDLC Orchestrator

Run a feature through the repository software delivery lifecycle one stage at a time.

Coordinate these skills:

- `jeff-explore-code-skill` - discovery, specs, gap, RFC, and planning
- `jeff-project-generator-skill` - backlog issues and Kanban
- `jeff-feature-implementation-skill` - application implementation
- `jeff-python-sdlc-delivery-skill` - tests, CI/CD, Docker, observability, and guarded deployment
- `jeff-sdd-ticket-skill` - specification-driven GitHub ticket and backlog breakdown
- `jeff-infrastructure-delivery-skill` - Terraform, Docker, AWS, LocalStack, rollback, and guarded apply
- `jeff-security-review-skill` - threat analysis and security Go/No-Go review
- `jeff-release-observability-skill` - health, telemetry, smoke tests, dashboards, alerts, and release evidence

Do not implement every stage automatically. Stop at human and consequential-action gates unless Jeff explicitly approves continuation.

## Triage intent before acting

Classify the request before selecting a stage:

- `execute`: the user asks to perform an authorized stage or continuation.
- `resume`: the user supplies a checkpoint, prior state, ticket, or PR and asks to continue.
- `inspect`: the user asks whether something happened, what the current state is, what remains, or how a rule works.
- `approve`: the user authorizes a gate that has just been presented.
- `explain`: the user asks for lessons, architecture, or a report without requesting mutation.

Treat `inspect` and `explain` as read-only. Do not turn “what's next,” “will this trigger?”, or a manual card move into execution authority. A current user “do it” authorizes only the previously described next action; preserve its scope, limits, and consequential-action gates.

Before an `execute` or `resume` action, identify the selected stage, prerequisite approvals, exact target resources, and mutation surface. If any are absent or contradictory, report and stop instead of inferring a broader workflow.

## Request input

Read the request for:

```text
Feature:
Repository:
Requested stage:
Execution mode:
Target environment:
Completion criteria:
Ticket:
GitHub Project:
Constraints:
Campaign isolation:
```

Defaults:

- Repository: current repository
- Execution mode: `step-by-step`
- Requested stage: `discover`
- Target environment: none
- Completion criteria: derive from the approved specification and explicitly selected delivery stages; do not assume deployment is required
- Ticket: create only when requested
- Constraints: repository conventions plus the feature specification
- Campaign isolation: use the current checkout unless an isolated worktree or
  disposable clone is explicitly required for destructive verification

Do not invent a target environment, deployment target, branch, project number, persistence choice, or secret.

## Execution modes

### Step-by-step

Run one stage, save or report its artifact, then stop.

Use prompts such as:

```text
Run the SDLC for "Add Todo priority".
Start at discovery.
Stop after each stage.
```

Resume with:

```text
Continue the Todo priority SDLC from the plan stage.
```

### Full workflow

Run through non-consequential stages, but stop at:

- specification approval
- implementation approval
- backlog creation approval
- deployment approval
- image publishing
- secret or credential creation

Use full workflow only when Jeff explicitly requests it.

### Stage-only

Run exactly one stage and make no later changes.

### Isolated campaign

Use an isolated campaign for destructive replacement tests, repository rewrites,
or validation that must not affect the user's active checkout. Before changing
anything:

1. Record the base revision, explicit worktree/path, and whether the active
   checkout had unrelated dirty changes.
2. Confirm the isolated path is disposable and that no push, commit, merge, or
   deployment is in scope unless separately approved.
3. Run all implementation and evidence commands from that path.
4. Preserve the active checkout; never copy isolated implementation back into it
   without a separate request and approval.
5. At completion or cancellation, stop launched processes and record cleanup.
   Removing the isolated worktree is destructive cleanup and requires a clear
   user intent or separate approval.

## Workflow stages

### 1. Discover

Invoke `jeff-explore-code-skill`.

Produce:

- entry points
- call chain
- dependencies
- affected files
- tests and configuration
- known technical debt
- unknowns

Save evidence to `docs/discovery/<feature>-discovery.md` or the repository's established analysis location.

### 2. Specify

Produce current-state and target-state specifications.

Create:

- `docs/specs/<feature>-current-state.md`
- `docs/specs/<feature>-target-state.md`
- `docs/specs/<feature>-gap-analysis.md`

Include functional requirements, acceptance criteria, non-functional requirements, security, observability, migration, risks, assumptions, and open decisions.

**Gate:** stop and ask for specification approval before planning.

### 3. Plan

Invoke `jeff-explore-code-skill` implementation planning.

Produce:

- `docs/plans/<feature>-implementation-plan.md`
- ordered tasks
- affected files
- tests
- migration and rollback
- acceptance evidence
- dependencies and prerequisites

If independent subsystems exist, use separate plans rather than one oversized plan.

**Gate:** stop and ask for implementation-plan approval before backlog or code changes.

### 4. Backlog

Invoke `jeff-project-generator-skill`.

Require explicit backlog-creation approval before creating a public issue or project item. An unambiguous request to create this ticket may satisfy that approval for the requested item; a plan approval alone does not. In full-workflow mode, stop and ask for this gate before mutation.

Record the exact backlog authority in the checkpoint: who approved, which
repository/project, issue/card scope, and the point at which approval occurred.
If backlog authorization is granted after discovery/specification/plan, resume
from the current evidence without repeating those stages.

Create one implementation ticket or a scoped epic/story/task breakdown.

Include:

- feature summary
- specification link
- implementation plan link
- acceptance criteria
- test plan
- delivery scope
- deployment scope
- open decisions

Set status to `Backlog` by default.

**Gate:** stop after backlog creation and report the issue or draft item URL.

### 5. Implement

Invoke `jeff-feature-implementation-skill`.

Implement test-first slices from the approved plan:

- model/domain
- repository/persistence
- service behavior
- HTTP or UI integration
- validation and error behavior
- migrations

Run focused tests after each slice.

Do not begin CI/CD or infrastructure work in this stage.

### 6. Test

Invoke `jeff-python-sdlc-delivery-skill` for Python repositories.

Verify:

- unit tests
- API or integration tests
- end-to-end tests
- lint and format
- dependency scan
- exact acceptance criteria

Return command evidence and unresolved failures.

Use `jeff-security-review-skill` before review when authentication, authorization, secrets, dependencies, public APIs, containers, or infrastructure are in scope.

If review finds conditions, record each finding against its revision. A code
fix closes a finding only after the final revision is re-reviewed.
Do not carry a prior pass, Conditional Go, or acceptance of an earlier revision
forward to changed code.

**Gate:** after implementation and tests, stop for human review before CI/CD or infrastructure changes. In full-workflow mode, complete the Test stage before this gate; in step-by-step or stage-only mode, stop at the requested stage boundary.

### 7. CI/CD

Add or update:

- `.github/workflows/`
- Docker packaging when approved
- health endpoint
- structured logging
- request or correlation IDs
- metrics/tracing only when approved

Do not push an image or deploy.

**Gate:** stop after local and CI verification.

Distinguish local checks from GitHub Actions results. When CI is selected, verify the run for the pushed commit and inspect warnings or annotations even if it passes. If publication or CI execution is not authorized or available, record the pending verification and stop rather than claiming the stage is complete.

### 8. Review

Review:

- specification coverage
- security
- architecture
- performance
- test gaps
- coding standards
- migration safety
- rollback

Return Go, No-Go, or Conditional Go.

For a linked Kanban item, move it to `Done` only after a `Go` review with no unresolved review conditions. This records delivery review completion, not deployment approval or deployment success.

### 9. Prepare deployment

Invoke `jeff-infrastructure-delivery-skill` for infrastructure and `jeff-release-observability-skill` for health, telemetry, smoke verification, and rollback criteria.

Produce but do not apply:

- target environment
- infrastructure changes
- secret requirements
- migration sequence
- rollback sequence
- smoke tests
- stop conditions

**Gate:** stop for explicit deployment approval.

### 10. Deploy

Only when explicitly approved:

- publish the approved image
- apply the approved infrastructure
- run migrations
- deploy the application
- run smoke tests
- verify health
- report rollback status

Use `jeff-release-observability-skill` after deployment for smoke tests and release evidence.

## Local POC completion

When the approved scope is a local proof of concept with no deployment, treat deployment preparation and deployment as out of scope, not as unfinished required stages. After the selected stages and review, verify the agreed acceptance criteria with local tests and an appropriate smoke test; include CI and merge evidence only when those were selected or required. Report warnings, data-loss or security limitations, and any unverified criteria.

Ask Jeff to accept the POC; record explicit acceptance in the checkpoint before reporting the POC complete. A passing review, green CI, or merged pull request alone is not user acceptance. If a criterion fails or acceptance is withheld, record the blocker and do not claim completion. A later deployment requires a separate target and explicit approval.

When a local service is requested:

1. Check the intended port. If occupied, do not stop or reuse the existing service; select an available local port or ask if the port is mandatory.
2. Start the intended service, verify readiness and the agreed smoke checks, and follow the runtime's process-lifetime rules. Do not leave a server running unless it is needed for the user's use.
3. In the final stage outcome, explicitly include the actual reachable URL with its chosen port, the readiness and smoke results, and relevant data-persistence limitations. If startup or verification fails, report the blocker instead of presenting the URL as ready.

The URL in the handoff must be the one verified, not the originally requested address; otherwise Jeff may connect to an unrelated service.

## Kanban stage synchronization

When a feature has an explicitly selected GitHub Project item, use `jeff-project-generator-skill` and `gh` to synchronize its Status as part of the relevant stage. Selecting an existing item or requesting its creation and stage tracking authorizes these status updates; it does not authorize creating other issues or project items. Do not select a project merely because it is linked to the repository. If no item was requested or selected, continue without GitHub changes.

These updates are skill-driven during an active run. Also distinguish the repository's separately deployed Kanban automation from an in-session skill run. For `jeff-gitcode/crewai-demo`, `.github/workflows/sdlc-kanban.yml` is a verified board poller: when `SDLC_AUTOMATION_ENABLED=true`, an enrolled open issue with the `sdlc-automation` label and current maintainer approval can cause `Ready` to assign Copilot and move to `In progress`. Do not generalize this behavior to another project or repository without verifying its workflow, tokens, project, label, and live evidence.

For a manual-card request, first verify the automation's workflow, current enablement, secrets' existence, target repository/project, and recent run rather than assuming the skill itself observed the move. Secret names may be inspected for presence; never retrieve or print secret values. If the workflow is disabled, absent, failing, or unverified, report that the move has no established trigger and do not simulate a dispatch. Never create a background trigger, credentials, labels, issues, or GitHub resources merely because a card move was mentioned; require the applicable explicit authorization.

Prevent double execution when both the skill and poller are in scope. Before setting an enrolled, approved item to `Ready`, check whether the repository poller is enabled. If it is enabled, moving to `Ready` can assign Copilot, so choose one execution path: either let the poller own implementation and monitor it, or explicitly keep automation disabled and implement through the skill. Do not move the item to `Ready` and then silently start a parallel local implementation. If Copilot is already assigned or an implementation claim exists, inspect and continue that work only when the user is resuming it; never dispatch a second agent.

| Trigger | Status |
|---|---|
| Approved backlog item created and added to the project | `Backlog` |
| Backlog gate passed and implementation plan approved, before implementation starts | `Ready` |
| Implementation starts | `In progress` |
| Required tests and checks pass | `In review` |
| Review returns `Go` with no unresolved conditions | `Done` |

Keep the item in `Backlog` at the backlog creation stop. On resumption, set `Ready` after the backlog gate and plan approval are confirmed; set `In progress` when implementation actually starts. Preserve `In review` through CI/CD and review until a successful review. A failed implementation or test must not advance the item to `In review`; a `No-Go` or `Conditional Go` review must not advance it to `Done`. Deployment stages do not change this status, and `Done` does not mean deployed.

Before each update, verify the project owner and number, item identity, current Status, and Status field and option IDs. Immediately before `In review`, re-verify the bound issue plan, PR/base/head revisions, and required current-head test or CI evidence. Immediately before `Done`, also require a final same-revision `Go` review report. If any revision changed after evidence was collected, block the transition and rerun the affected test or review. If a feature has multiple items, update only those explicitly in scope for the stage; ask when their mapping is unclear. Never create an item solely to enable synchronization. If the current status is already the target, verify it and skip the mutation. An unset status is an expected prior state only when setting `Backlog` on a newly created item. Otherwise, if the current status differs from both the expected prior state and target, stop and resolve the discrepancy with Jeff rather than overwriting another change.

For a confirmed project and item, inspect the project, fields, and items with `gh project view`, `gh project field-list`, and `gh project item-list`, following pagination as needed. Use the actual IDs returned for the item, project, Status field, and target option:

```sh
gh project item-edit --id ITEM_ID --project-id PROJECT_ID --field-id STATUS_FIELD_ID --single-select-option-id TARGET_OPTION_ID
```

Re-read the item to verify its status after every update. If access, scopes, IDs, an expected status option, an update, or verification is unavailable, stop and report the exact blocker; do not claim synchronization succeeded. Record completed stage evidence and the pending transition in the checkpoint so a retry does not repeat completed work. Do not create or alter project fields or options to fix a mismatch without authorization.

When inspecting automated runs, treat the following as separate evidence:

1. A successful poll confirms only the actions actually recorded in its output and on the issue/board.
2. Assignment to Copilot can produce a draft PR, including one with no changed files. Draft, empty, or ambiguous PRs must not advance implementation to `In review`.
3. Repeat polls must not duplicate the same assignment or revision claim. A failed or ambiguous dispatch may require human reconciliation before retry.
4. Validate workflow checkout prerequisites before launch. A tracked gitlink without matching `.gitmodules` metadata can fail `actions/checkout` before the poller executes.
5. Closing an issue may cause GitHub's own Project automation to move its card to `Done`. That is not evidence of this SDLC's full review and must not be reported as review-driven completion.
6. Only the separate verified `In review` path can return a `Go`, `Conditional Go`, or `No-Go`; report the actual review evidence and do not infer it from assignment, CI, PR closure, issue closure, or the built-in board behavior.
7. If live automation is enabled, verify it through its own workflow run, issue comments, assignees, linked PR, and card. Do not use a local invocation of the poller's Python modules as proof that hosted GitHub Actions dispatch works.

## Resume and checkpoint format

Maintain a checkpoint in the session or in `docs/sdlc/<feature>-checkpoint.md`.

```markdown
# <Feature> SDLC Checkpoint

Feature:
Repository:
Execution mode:
Campaign path:
Base revision and active-checkout dirty state:
Current stage:
Completed stages:
Approved stages:
Completion criteria and user acceptance:
Artifacts:
Ticket:
Backlog creation approval and scope:
GitHub Project owner, number, item ID, and URL:
Verified Kanban status:
Status transition source/evidence:
Approved plan revision:
Issue URL and item enrollment label:
PR number, base revision, head revision, draft state:
CI workflow, run ID, check ID, and conclusion:
Final review revision and decision:
Pending Kanban transition:
Open decisions:
Unresolved failures:
Next stage:
Stop reason:
```

Use the checkpoint to resume without repeating completed discovery or implementation. A checkpoint is historical evidence, not authority over the current repository or GitHub state. Re-read the selected issue, approval, linked PR, revisions, CI evidence, and board status at resume. Bind any dispatch or status transition to the currently verified values. If the current values contradict the checkpoint, stop and reconcile rather than overwriting the newer state or replaying a completed dispatch.

For a feature resumed from an automated `In progress` card, assignment and a draft PR prove that implementation was dispatched, not that implementation or testing completed. Inspect the approved plan and PR content before selecting the stage. A non-draft, nonempty PR and passing current-head evidence are prerequisites for `In review`; they do not bypass the human implementation-review gate or prove a full SDLC `Go`.

At campaign completion, reconcile the checkpoint and review artifact with the
same explicit acceptance record. Do not leave one artifact saying accepted while
another says acceptance is still required. Unless Jeff explicitly requests a
running handoff for use, stop the launched smoke service and verify no campaign
process remains. If a running handoff is requested, keep the campaign open,
record the verified PID/URL and lifetime decision, and do not claim cleanup is
complete.

## Stage commands

Accept natural language or a staged command:

```text
/sdlc-discover <feature>
/sdlc-spec <feature>
/sdlc-plan <feature>
/sdlc-backlog <feature>
/sdlc-implement <feature>
/sdlc-test <feature>
/sdlc-cicd <feature>
/sdlc-review <feature>
/sdlc-prepare-deploy <feature>
/sdlc-deploy <feature>
```

Commands are workflow shortcuts, not an instruction to skip human gates.

## Required output

For each stage:

```markdown
## Stage
## Feature
## Outcome
## Evidence
## Artifact
## Remaining Decisions
## Next Stage
## Stop Reason
```

For `inspect` or `explain`, use the same headings only when they help. Lead with the verified outcome and do not manufacture an artifact, stage completion, or mutation.

## Failure behavior

- Stop when acceptance criteria are ambiguous.
- Stop when a required target or credential is unavailable.
- Stop when verification fails.
- Stop when an expected Kanban transition cannot be verified; preserve the completed work and record the pending transition.
- Do not mark a stage complete if its artifact or validation is missing.
- Report exact commands and unresolved issues.
- Resume only after reconciling the checkpoint with verified current state and resolving the blocker.

## Guardrails

- Never skip a gate for implementation, deployment, credentials, or public resources.
- Never claim a completed stage without evidence.
- Never overwrite approved specs or plans silently.
- Never infer a branch, environment, project number, or repository name.
- Never deploy or mutate cloud infrastructure without explicit approval.
- Do not infer permission to create a PR, push, merge, or deploy from a stage transition; obtain the appropriate explicit authorization.
- Never commit secrets or expose authentication data.
- Preserve the feature's existing behavior outside its scope.
