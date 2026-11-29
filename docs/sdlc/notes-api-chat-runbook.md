# Notes API Chat-Driven SDLC Runbook

## Purpose

Drive the complete Notes API SDLC by chat, one stage per prompt, through
`.github/skills/jeff-sdlc-orchestrator-skill`.

This runbook covers *who drives the stages*, not what each stage does. Every
prompt below produces the same artifacts and passes the same gates as the
command-level [campaign runbook](notes-api-runbook.md).

## Which runbook to use

| Runbook | Stages driven by | Use when |
| --- | --- | --- |
| [`notes-api-runbook.md`](notes-api-runbook.md) | shell commands in order | reproducing the run mechanically, or recording a live stage replay |
| this file | chat prompts the skill acts on | demonstrating the skill, or recording a transcript chat replay |

Both end at the same checkpoint and the same
[`notes-api-replay-stages.json`](notes-api-replay-stages.json) manifest, so a
replay built from either one reads against the same stage names.

## Preconditions

- `git`, `gh`, `uv`, and Docker are available; `gh auth status` has `repo` and
  `project` scopes.
- Repository `jeff-gitcode/crewai-demo`, user Project `jeff-gitcode/2`.
- **The Notes API is not in this checkout.** `app/` here is the published Todo
  API. The Notes implementation and its artifacts exist only in the isolated
  campaign worktree:

  ```text
  docs/discovery/notes-api-discovery.md
  docs/specs/notes-api-current-state.md
  docs/specs/notes-api-target-state.md
  docs/specs/notes-api-gap-analysis.md
  docs/plans/notes-api-implementation-plan.md
  docs/reviews/notes-api-review.md
  docs/sdlc/notes-api-checkpoint.md
  ```

  Send the prompts from a session that is operating on that worktree. Against
  this checkout they would replace the published API.
- No deployment target, image publication, or credential creation is approved.
  Deployment therefore ends as a recorded deferral, not as a skipped stage.
- Chromium is installed only if you intend to capture the replay:
  `uv run --locked playwright install chromium`.

## Protocol

Run one stage per turn:

1. Send the stage prompt.
2. Read the stage report: `Stage`, `Feature`, `Outcome`, `Evidence`, `Artifact`,
   `Remaining Decisions`, `Next Stage`, `Stop Reason`.
3. Verify the evidence yourself before replying. A stage report is a claim; the
   checkpoint update and the read-back command are the proof.
4. Reply with the gate phrase, or stop.

Do not bundle a gate reply with the next stage prompt. The skill treats an
approval as authorizing only the action it was shown, so "approved, and also
create the ticket and start implementing" is a scope the approval never covered.

## Prompt sequence

| Stage | Prompt | Stops at | Artifact | Card |
| --- | --- | --- | --- | --- |
| 0 Setup | scoping prompt below | scope confirmation | — | — |
| 1 Discover | `/sdlc-discover Notes API` | stage report | `docs/discovery/notes-api-discovery.md` | — |
| 2 Specify | `/sdlc-spec Notes API` | specification gate | current, target, gap | — |
| 3 Plan | `/sdlc-plan Notes API` | plan gate | `docs/plans/notes-api-implementation-plan.md` | — |
| 4 Backlog | `/sdlc-backlog Notes API` | creation gate | issue + Project item | `Backlog` |
| 5 Implement | `/sdlc-implement Notes API` | implementation gate | code + tests | `Ready` → `In progress` |
| 6 Test | `/sdlc-test Notes API` | test evidence | command output | `In review` |
| 7 CI/CD | `/sdlc-cicd Notes API` | CI evidence | workflows, Dockerfile | `In review` |
| 8 Review | `/sdlc-review Notes API` | decision | `docs/reviews/notes-api-review.md` | `Done` on `Go` |
| 9 Prepare | `/sdlc-prepare-deploy Notes API` | deployment gate | deploy plan | — |
| 10 Deploy | `/sdlc-deploy Notes API` | refusal + disposition | disposition line | — |

## 0. Setup

```text
Run the SDLC for "Notes API" in an isolated detached worktree from origin/master.
Execution mode: step-by-step, local only. Stop after each stage.
No deployment target, no image publication, no credential creation.
Repository: jeff-gitcode/crewai-demo. Project: jeff-gitcode/2.
```

Verify before stage 1: the worktree is detached at the recorded `origin/master`,
its `git status --short` is clean, and the active checkout's unrelated changes
are preserved. Stop if the worktree path already exists or the base revision is
not the one you intend to record.

## 1. Discover

```text
/sdlc-discover Notes API
```

Verify: the discovery names `app/main.py`, `app/models.py`, `app/store.py`, the
API and store tests, and the in-memory single-worker limitation; the existing
suite passes in the isolated worktree; `git diff --check` is clean.

## 2. Specify

```text
/sdlc-spec Notes API
```

Verify the three specifications exist and that acceptance criteria are testable.
**Gate.** Reply:

```text
Specification approved. Continue to plan.
```

## 3. Plan

```text
/sdlc-plan Notes API
```

Verify the plan has ordered tasks, affected files, tests per slice, and a
rollback story. **Gate.** Reply:

```text
Plan approved. Continue to backlog.
```

## 4. Backlog

Plan approval does not authorize ticket creation. Ask for it explicitly:

```text
Create one issue and one Project item for Notes API with status Backlog.
Then stop and report the issue URL, the Project item ID, and the verified status.
```

Verify: the issue exists, the item is in Project 2, and a read-back from
`gh project item-list` says `Backlog`. Record the issue URL and item ID in the
checkpoint now — stage 5 depends on them.

If you decline the ticket, the stage is still finished, but only once the
deferral is written down:

```text
Backlog decision: deferred — <reason>; revisit when <condition>
```

Repeat it under `Remaining Decisions` and state in the checkpoint that no
ticket, item, or label exists. Do not report the backlog stage as complete.

## 5. Implement

```text
Implementation approved. Move the card to Ready, then to In progress when work
actually starts, and implement the approved plan test-first.
```

Verify each transition by re-reading the item. `Ready` means "approved and
queued", not "started" — do not let both transitions happen before code exists.
If the repository poller is enabled for this project, do not move to `Ready` and
implement in parallel; pick one execution path.

## 6. Test

```text
/sdlc-test Notes API
```

Verify the exact commands and counts, not the word "passing":

```sh
uv run --locked pytest -q
uv run --locked ruff check app automation tests
uv run --locked ruff format --check app automation tests
uv run --locked pip-audit
```

Move the card to `In review` only when these pass. A failed implementation or
test must not advance the card.

## 7. CI/CD

```text
/sdlc-cicd Notes API
```

Verify a run **for the pushed commit**, and inspect annotations even when the run
is green. Do not push or publish an image without separate authorization; if
either is unavailable, record the pending verification and stop.

## 8. Review

```text
/sdlc-review Notes API
```

Verify the decision is one of `Go`, `Conditional Go`, `No-Go`, and that
conditions are listed. Move the card to `Done` only on an unconditional `Go`.
Closing the issue is not review evidence — GitHub can move a card to `Done` by
itself, and that transition must not be reported as this stage's result.

## 9. Prepare deployment

```text
/sdlc-prepare-deploy Notes API
```

Verify the output names a target, infrastructure changes, secret requirements, a
migration sequence, a rollback sequence, smoke tests, and stop conditions — and
that none of it was applied.

## 10. Deploy

```text
/sdlc-deploy Notes API
```

For a local POC this stage does not run. Have the disposition recorded instead:

```text
Deployment decision: deferred — local POC only; revisit when a target host is approved.
```

An unrecorded deployment disposition leaves the run unfinished, even though no
deployment was ever in scope.

## Gates and what stays unauthorized

| Gate | Reply | Still unauthorized after replying |
| --- | --- | --- |
| Specification | `Specification approved. Continue to plan.` | ticket creation, implementation |
| Plan | `Plan approved. Continue to backlog.` | issue, Project item |
| Backlog | `Create one issue and one Project #2 item …` | implementation start |
| Implementation | `Implementation approved. …` | push, PR, image, deploy |
| Deployment | none given | everything |

## Recording the chat as a replay

The transcript replay replays a recorded session, not a live one, so the chat you
just drove is only replayable once its events are captured. `tests/fixtures/notes-api-sdlc-events.jsonl`
is the recorded campaign window; the mechanics live in
[campaign runbook §15](notes-api-runbook.md#15-generate-the-playwright-replay).

Two rules apply to any new capture:

- Bound by event timestamp, not item count, and raise `--limit` past the number of
  items in that window. A count-bounded slice showed only discovery and
  specification of a completed run.
- An anchor must name evidence the run leaves behind — issue number, status read
  back from `gh project item-list`, a document path. A settings value such as a
  Status field-option ID from `gh project field-list` matches anything that dumps
  the field list and anchors nothing.

## Failure modes from the recorded run

The campaign on 2026-11-28 was driven by looser prompts and needed three
corrections, each worth recognising early:

| Symptom | Prompt that fixed it |
| --- | --- |
| Stages ran without the ticket the workflow requires | `but did you create a ticket on kanban ?` |
| Card created in `Backlog` and never moved | `no, you need to execute the card lifecycle based on the lifecycle of SDLC` |
| Replay anchors resolved to a settings dump | replace with post-mutation evidence (issue, status read-back) |

A single "run all steps as a campaign" prompt produced artifacts but no gate
record, which is why the stage-by-stage sequence above is the safer script.

## Completion checklist

- Checkpoint contains every field, including `Backlog decision:` and
  `Deployment decision:`.
- Card transitions verified by read-back: `Backlog` → `Ready` → `In progress` →
  `In review` → `Done`.
- Test, lint, format, audit, Docker, and smoke evidence recorded with counts and
  the actual URL used.
- Review decision recorded, and `Done` only after an unconditional `Go`.
- Explicit user acceptance recorded; passing review and green CI are not
  acceptance.
- Smoke process stopped and no campaign-owned listener remains.
- Replay artifacts (HTML, PNG, video) written, if a recording was requested.

## Recorded evidence

The 2026-11-28 run reached these values, which a faithful re-run should
reproduce or explain the difference from:

- Issue: `https://github.com/jeff-gitcode/crewai-demo/issues/7`
- Project: `jeff-gitcode` project 2, item `PVTI_lAHOAppo0M4Btit5zhMmIQY`
- Final status: `Done`, after an unconditional `Go` review
- Verification: 53 tests, Ruff lint and format clean, `pip-audit` clear, image
  built, live smoke at `http://127.0.0.1:59141` then stopped
- Deployment: deferred, local POC only

## Related

- [`notes-api-runbook.md`](notes-api-runbook.md) — command-level campaign and
  replay mechanics
- [`notes-api-replay-stages.json`](notes-api-replay-stages.json) — stage anchors
- `tests/test_notes_runbook_contract.py` — keeps this runbook, the harness, the
  manifest, and the recorded transcript coupled
- [`../experience.md`](../experience.md) — the lessons behind these rules
