# Add Notes API — Chat Runbook

## Purpose

Run `.github/skills/jeff-sdlc-orchestrator-skill` for the feature **Add Notes
API** as a chat conversation, in `full-workflow` mode, stopping only at
consequential gates.

This is a **script, not a record**. Every bubble below is what the assistant is
expected to say at that step and what evidence must accompany it. Nothing here
claims a run already happened.

- Recorded transcript of the previous campaign:
  [`notes-api-chat-runbook.md`](notes-api-chat-runbook.md)
- Command-level campaign mechanics:
  [`notes-api-runbook.md`](notes-api-runbook.md)

## Mode and gate set

| Item | Value |
| --- | --- |
| Repository | `jeff-gitcode/crewai-demo` |
| Project | `jeff-gitcode/2` |
| Mode | `full-workflow` — runs through non-consequential stages |
| Stops | specification, plan, backlog, implementation review, deployment; closeout acceptance stops separately |
| Also gated | image publication, credential creation |
| Target environment | none |
| Completion criteria | derived from the approved target-state spec, not assumed |

`full-workflow` is not "no gates". It means the run continues between stops
instead of after every stage, so each stop carries more weight.

## Preconditions

- `git`, `gh`, `uv`, Docker. `gh auth status` has `repo` and `project` scopes.
- The run happens in an **isolated detached worktree**, never in this checkout:
  `app/` here is the published Todo API and must survive untouched.
- Chromium installed only if the run is to be replayed.
- No deployment target, image publication, or credential creation is approved.

Record the start evidence before Step 0:

```sh
git status --short
git rev-parse HEAD
gh repo view jeff-gitcode/crewai-demo --json nameWithOwner,visibility,url
gh project view 2 --owner jeff-gitcode --format json
```

## Step 0 · user · entry

```text
Run the SDLC for "Add Notes API". Full workflow: stop at specification, plan,
backlog, implementation-review, and deployment gates.
```

## Step 1 · assistant · triage

> Intent `execute`; repository `jeff-gitcode/crewai-demo`; stage `discover`;
> mode `full-workflow`; target environment none; ticket created only on
> approval; completion criteria derived after spec approval. No branch, project
> number, secret, or deployment target is inferred.

Triage is a contract, not a formality. If any field above is wrong, correct it
here — after this turn the run proceeds unattended between gates.

## The steps

| # | Stage | Assistant says | Tool / artifact | Gate |
| --- | --- | --- | --- | --- |
| 2 | 1 Discover | "Stage 1 · Discover — reading the existing API surface, store, and tests before proposing anything." | view `app/models.py`, `app/store.py`, `app/main.py`, `tests/*`, `docs/specs/*` → `docs/discovery/notes-api-discovery.md` | none |
| 3 | 1 Discover (report) | Outcome · Evidence · Artifact · Remaining Decisions (id scheme, ownership, pagination) · Next Stage | — | — |
| 4 | 2 Specify | "Stage 2 · Specify — writing current state, target state, and gap analysis for notes." | `docs/specs/notes-api-{current-state,target-state,gap-analysis}.md`; N1–N8, acceptance criteria, security, observability, migration, risks, open decisions | **STOP — specification approval** |
| 5 | user | "Approve the specification; continue to plan." | — | spec gate passed |
| 6 | 3 Plan | "Stage 3 · Plan — ordered test-first slices with affected files, tests, rollback, and acceptance evidence." | `docs/plans/notes-api-implementation-plan.md` | **STOP — plan approval** |
| 7 | user | "Approve the plan; continue to backlog." | — | plan gate passed |
| 8 | 4 Backlog | "Stage 4 · Backlog — a public issue needs your explicit approval. Create it, or record the deferral?" | `gh issue create`, `gh project item-add`/`item-edit` → issue URL + item ID at `Backlog`; refusal → `Backlog decision: deferred — <reason>; revisit when <condition>` | **STOP — backlog approval / report URL** |
| 9 | 4 Backlog (ready) | "Plan approved and backlog gate passed — moving the card to `Ready`." | re-read item, require `Ready` | — |
| 10 | 5 Implement | "Stage 5 · Implement — slice 1 model, then store, service, routes, validation, pagination. Tests written red first." | `app/models.py`, `app/store.py`, `app/main.py`, `tests/test_*.py`; focused `pytest` per slice; card → `In progress` | — |
| 11 | 6 Test | "Stage 6 · Test — unit, API, E2E, lint, format, dependency audit, and each acceptance criterion." | `pytest -q`, `ruff check`, `ruff format --check`, `pip-audit`; security review because notes hold user text | **STOP — implementation review, before CI/CD** |
| 12 | 7 CI/CD | "Stage 7 · CI/CD — workflow, health, structured logs, request IDs; I will not push or deploy." | `.github/workflows/*`; `gh run view <id>` for the head SHA, warnings inspected | — evidence required, not a gate |
| 13 | 8 Review | "Stage 8 · Review — coverage, security, architecture, performance, test gaps, standards, migration, rollback." → Go / Conditional Go / No-Go | `docs/reviews/notes-api-review.md`; card → `Done` only on clean Go | — |
| 14 | 9 Prepare deployment | "Stage 9 · Prepare — target environment, image, secrets, migrations, rollback, smoke tests, stop conditions. Nothing applied." | infrastructure + observability artifacts | **STOP — deployment approval** |
| 15 | 10 Deploy | "Stage 10 · Deploy — not approved, so nothing is published." | `Deployment decision: deferred — <reason>; revisit when <target approved>` | — |
| 16 | Closeout | "Checkpoint written; acceptance criteria verified; user acceptance not yet recorded." | `docs/sdlc/add-notes-api-checkpoint.md`, all template fields | **STOP — POC acceptance** |

Steps 9 and 15 exist because both are easy to lose between stops: the card must
be `Ready` before implementation and the deployment disposition must be written
even when nothing deploys.

Six markers read `STOP`; the declared gate set is five because the closeout
acceptance is a handover, not an SDLC stage. CI/CD is not a gate at all: it runs
between the implementation review and deployment preparation, and it produces
evidence rather than asking for permission.

## Mandatory report at every stop

Each stop ends with these eight headings. A stage whose artifact or verification
is missing is not reported as complete.

```text
## Stage
## Feature
## Outcome
## Evidence
## Artifact
## Remaining Decisions
## Next Stage
## Stop Reason
```

Accepted and rejected:

| Rejected | Why |
| --- | --- |
| "Tests pass." | no command, no count |
| "Card updated." | no read-back |
| "Deployment not needed." | disposition not recorded, no re-entry condition |
| "Review done." | decision missing; `Done` needs unconditional `Go` |
| "Checkpoint written." | fields not enumerated |

## Scope of the spec

N1–N8 must all appear in the target state, or the gap analysis must justify the
omission:

| Id | Requirement |
| --- | --- |
| N1 | Create a note |
| N2 | List notes with `limit`/`offset` |
| N3 | Get a note by id |
| N4 | Patch a note |
| N5 | Delete a note |
| N6 | Tag notes |
| N7 | Search notes |
| N8 | Validation and error behavior |

Open decisions at the specification gate normally include the id scheme
(UUID vs integer), ownership/authorization, and pagination defaults. They are
recorded, not silently chosen.

## Gate replies

| Gate | Send | Still unauthorized afterwards |
| --- | --- | --- |
| Specification | `Approve the specification; continue to plan.` | ticket creation, implementation |
| Plan | `Approve the plan; continue to backlog.` | issue, Project item, `Ready` |
| Backlog | `Create one issue and one Project #2 item, status Backlog, then stop and report the URL.` | implementation start |
| Implementation review | `Implementation approved. Continue to test and CI/CD.` | push, PR, image, deploy |
| Deployment | none — defer instead | everything |

An approval authorizes only the action it was shown. Do not attach a second
request to a gate reply.

## Kanban route

```text
Backlog (creation) → Ready (plan approved) → In progress (implementation starts)
→ In review (tests pass) → Done (clean Go)
```

- Every update re-reads the item with `gh project item-list` and requires the
  exact new status. A write without a read-back is not evidence.
- `Ready` belongs after the **backlog gate and plan approval**, before
  implementation — not after it.
- `Conditional Go` and `No-Go` do not advance the card. Only an unconditional
  `Go` reaches `Done`.
- A failed test cannot produce `In review`.
- If the repository poller is enabled, do not send the card to `Ready` and also
  implement locally: the poller may assign Copilot, and two implementations
  cannot share one item.
- Do not add the `sdlc-automation` label when this run owns execution.
- GitHub may move a card to `Done` when an issue closes. That is not review
  evidence and must not be reported as this stage's result.

## Deployment dispositions

Exactly one of these must appear in the checkpoint and under `Remaining
Decisions`:

```text
Deployment decision: deployed — <image/target/digest, URL, smoke evidence>
Deployment decision: prepared, not applied — <artifacts, pending approval>
Deployment decision: deferred — <reason>; revisit when <condition>
```

For a local POC the last one is expected, with the condition naming the missing
authorization — not "not in scope".

## Failure modes this script prevents

| Failure | Prevented by |
| --- | --- |
| Gates closed by the assistant's own text | Steps 5, 7 are user turns with exact replies |
| Four stages running with no ticket | Step 8 stops for approval before the backlog is skipped |
| Card created but never moved | Steps 9 and 10 name the transitions; Kanban route requires read-backs |
| `Done` claimed from a `Conditional Go` | Step 13 rule |
| Deployment silently dropped | Step 15 requires one of the three dispositions |
| Stage claimed complete with no artifact | The eight-heading report |
| Replacing the published Todo app | Preconditions: isolated detached worktree only |

## Verification commands

| Stage | Command |
| --- | --- |
| Discover | `git status --short`, `git diff --check`, existing `pytest -q` |
| Test | `uv run --locked pytest -q`, `ruff check`, `ruff format --check`, `pip-audit` |
| CI/CD | `gh run list`, `gh run view <id> --log-failed` |
| Backlog / Kanban | `gh project item-list 2 --owner jeff-gitcode --format json` |
| Smoke | `curl -fsS <url>/health`, CRUD on the recorded port, then stop the server |

## Closeout

At Step 16 the run is complete only when:

- every gate above has a user turn;
- the checkpoint has all template fields, including `Backlog decision:` and
  `Deployment decision:`;
- card transitions were each verified by read-back;
- test, lint, format, audit, Docker, and smoke evidence is recorded with counts
  and the actual URL used, and the smoke process is stopped;
- the published checkout is unmodified;
- user acceptance is recorded explicitly — a passing review, green CI, or a
  merged PR is not acceptance.

## Related

- [`notes-api-chat-runbook.md`](notes-api-chat-runbook.md) — recorded transcript
  of the 2026-11-28 campaign
- [`notes-api-runbook.md`](notes-api-runbook.md) — command-level campaign and
  replay mechanics
- [`notes-api-replay-stages.json`](notes-api-replay-stages.json) — replay anchors
- [`../experience.md`](../experience.md) — lessons behind these rules
