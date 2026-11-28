---
name: jeff-sdlc-orchestrator-skill
description: Use when Jeff asks to run or define a step-by-step SDLC workflow for a feature, run a delivery stage by stage, resume implementation after an approval, create an SDD ticket, or orchestrate discovery, specification, planning, backlog, implementation, testing, CI/CD, review, and deployment. Accept a feature and optional stage, stop for approval gates, preserve artifacts, and resume from the last completed stage.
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

## Request input

Read the request for:

```text
Feature:
Repository:
Requested stage:
Execution mode:
Target environment:
Ticket:
Constraints:
```

Defaults:

- Repository: current repository
- Execution mode: `step-by-step`
- Requested stage: `discover`
- Target environment: none
- Ticket: create only when requested
- Constraints: repository conventions plus the feature specification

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

**Gate:** stop for review before CI/CD or infrastructure changes.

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

## Resume and checkpoint format

Maintain a checkpoint in the session or in `docs/sdlc/<feature>-checkpoint.md`.

```markdown
# <Feature> SDLC Checkpoint

Feature:
Repository:
Execution mode:
Current stage:
Completed stages:
Approved stages:
Artifacts:
Ticket:
Open decisions:
Unresolved failures:
Next stage:
Stop reason:
```

Use the checkpoint to resume without repeating completed discovery or implementation.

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

## Failure behavior

- Stop when acceptance criteria are ambiguous.
- Stop when a required target or credential is unavailable.
- Stop when verification fails.
- Do not mark a stage complete if its artifact or validation is missing.
- Report exact commands and unresolved issues.
- Resume only from the checkpoint state after the blocker is resolved.

## Guardrails

- Never skip a gate for implementation, deployment, credentials, or public resources.
- Never claim a completed stage without evidence.
- Never overwrite approved specs or plans silently.
- Never infer a branch, environment, project number, or repository name.
- Never deploy or mutate cloud infrastructure without explicit approval.
- Never commit secrets or expose authentication data.
- Preserve the feature's existing behavior outside its scope.
