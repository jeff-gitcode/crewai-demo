# Notes API SDLC Campaign Runbook

## Purpose

Replay the isolated Notes API campaign to verify
`jeff-sdlc-orchestrator-skill` end to end without replacing the published Todo
API.

This runbook is local and guarded. It creates a temporary worktree, may create
one approved GitHub issue and Project item, and never deploys or publishes an
image.

Every stage below is written so the run can be captured as a Playwright replay
(Section 15): either as a live stage dashboard over the real subprocess checks,
or as a chat replay of the recorded transcript with per-stage narration.

This file drives the stages with shell commands. To drive the same stages by
chat prompts, with the skill itself acting on each one, use
[`notes-api-chat-runbook.md`](notes-api-chat-runbook.md); both share this file's
artifacts, gates, and replay manifest.

## Preconditions

- `git`, `gh`, `uv`, Docker, and Python 3.12 are available.
- `gh auth status` has `repo` and `project` scopes.
- Repository: `jeff-gitcode/crewai-demo`.
- Project: user project `jeff-gitcode/2`.
- Playwright Chromium is installed for replay capture:
  `uv run --locked playwright install chromium`.
- The active checkout's unrelated changes are known and preserved.
- No real credential value is written to files, logs, issue bodies, or prompts.
- Explicit authorization is obtained at each consequential gate below.

Record the start evidence:

```sh
git status --short
git rev-parse HEAD
git rev-parse --verify origin/master
gh repo view jeff-gitcode/crewai-demo \
  --json nameWithOwner,visibility,url
gh project view 2 --owner jeff-gitcode --format json
gh project field-list 2 --owner jeff-gitcode --format json
```

## Replay capture

The runbook supports two capture modes, both driven by Playwright:

| Mode | Script | Shows |
|---|---|---|
| Live stage replay | `scripts/playwright_notes_runbook.py` | A stage dashboard driven by the real subprocess checks, with optional video |
| Transcript chat replay | `scripts/sdlc_chat_replay.py` | The recorded agent chat with per-stage narration, secrets redacted |

Both modes depend on this runbook producing the evidence named below. Emit each
step in order, with the exact artifact name, so the replay anchors resolve.
Anchors are searched in this order, each starting after the previous one, so one
patch that lists several documents cannot anchor two stages to the same item.
Build evidence the run really leaves: a created ticket, a status read back from
`gh project item-list`, or a named document, not a settings value.

| Runbook section | Replay stage | Evidence the replay matches |
|---|---|---|
| 1. Create the isolated campaign | `Stage 0 · Setup` | campaign path `notes-api-sdlc` |
| 2. Discover | `Stage 1 · Discover` | `docs/discovery/notes-api-discovery.md` |
| 3. Specify | `Stage 2 · Specify` | `docs/specs/notes-api-target-state.md` |
| 4. Plan | `Stage 3 · Plan` | `docs/plans/notes-api-implementation-plan.md` |
| 5. Backlog | `Stage 4 · Backlog` | created ticket `issues/7`, recorded in the checkpoint |
| 6. Move the card to Ready | `Stage 5 · Ready` | kanban verified `Backlog → Ready` |
| 7. Start implementation | `Stage 6 · Implement` | `NoteCreate` |
| 8-9. Focused and full verification | `Stage 7 · Test` | `pytest` |
| 10. Live smoke test | `Stage 8 · Live smoke` | `uvicorn app.main:app` |
| 11. Move to In review | `Stage 9 · In review` | item read back as `"status":"In review"` |
| 12. Review | `Stage 10 · Review` | `docs/reviews/notes-api-review.md` |
| 13. Move to Done | `Stage 11 · Done` | item read back as `"status":"Done"` |
| 14. Acceptance | `Acceptance` | appended after the last chat item |
| Out of scope | `Deployment decision · deferred` | appended after the last chat item |

The live script emits its own card names through `window.setStage`. This block
is the contract: `tests/test_notes_runbook_contract.py` fails when the script and
this list diverge, so rename both together or not at all.

```text
Discover
Specify
Specification approval
Plan
Plan approval
ruff_check
ruff_format
pytest
audit
docker
browser smoke
implementation
GitHub issue
Backlog
Project item
Ready
In progress
In review
Review
Done
Acceptance
Replay complete
```

The transcript replay uses `docs/sdlc/notes-api-replay-stages.json`, whose
`match` anchors are the evidence strings above; a re-run that changes the
tool-call count still resolves, and an anchor that finds nothing fails loudly
instead of rendering a misleading stage.

## Lifecycle

```mermaid
stateDiagram-v2
    [*] --> Discover
    Discover --> Specify
    Specify --> SpecApproval
    SpecApproval --> Plan: approved
    Plan --> PlanApproval
    PlanApproval --> Backlog: approved
    Backlog --> Ready: card and approvals verified
    Ready --> InProgress: implementation starts
    InProgress --> InReview: checks pass
    InReview --> Done: same-revision Go
    Done --> Acceptance
    Acceptance --> [*]: explicit POC acceptance
    SpecApproval --> [*]: rejected
    PlanApproval --> [*]: rejected
```

## 1. Create the isolated campaign

Choose a new, non-existent path:

```sh
export CAMPAIGN_PATH="$HOME/.copilot/session-state/$USER/notes-api-sdlc"
git worktree add --detach "$CAMPAIGN_PATH" origin/master
git -C "$CAMPAIGN_PATH" rev-parse --short HEAD
git -C "$CAMPAIGN_PATH" status --short
```

Expected:

- detached worktree at the recorded `origin/master` revision
- no changes in the active checkout
- no push, merge, deployment, or cloud mutation is authorized

Stop if the campaign path exists, the base revision is unexpected, or the active
checkout state cannot be preserved.

## 2. Discover

Inspect only the isolated worktree:

```sh
cd "$CAMPAIGN_PATH"
uv run --locked pytest -q
uv run --locked ruff check app automation tests
```

Create:

```text
docs/discovery/notes-api-discovery.md
```

Record:

- entry point: `app/main.py`
- models: `app/models.py`
- storage: `app/store.py`
- API/store tests
- Python, FastAPI, Pydantic, uv, CI, and Docker constraints
- in-memory and one-worker limitations

Verify the discovery before moving on:

```sh
git diff --check
git status --short
```

## 3. Specify

Create:

```text
docs/specs/notes-api-current-state.md
docs/specs/notes-api-target-state.md
docs/specs/notes-api-gap-analysis.md
```

Required target contract:

| Requirement | Value |
|---|---|
| Model | `id`, `title`, `content` |
| Title/content | strict, nonblank string |
| Create | `POST /notes` returns `201` |
| List/read | `GET /notes`, `GET /notes/{id}` |
| Update | `PATCH /notes/{id}` |
| Delete | `DELETE /notes/{id}` returns `204` |
| Missing record | `404` |
| Invalid input | `422` |
| Persistence | process-local memory |
| Authentication | out of scope |
| Deployment | out of scope |

**Gate:** request and record explicit specification approval. Do not plan until
it is granted.

## 4. Plan

After specification approval, create:

```text
docs/plans/notes-api-implementation-plan.md
```

The plan must identify:

- changed model, store, route, test, README, and container naming
- focused and full verification
- dependency audit and Docker build
- actual-port smoke test
- rollback by discarding the detached worktree
- no GitHub, secret, publication, cloud, or deployment actions unless separately
  approved

**Gate:** request and record explicit implementation-plan approval.

## 5. Backlog

Only if Jeff explicitly authorizes a ticket, create issue and Project item
operations. Do not infer this from plan approval.

Create the issue:

```sh
gh issue create \
  --repo jeff-gitcode/crewai-demo \
  --title '[SDD] Isolated FastAPI Notes API orchestration campaign' \
  --body-file ISSUE_BODY.md
```

Add the created issue to Project #2:

```sh
export ISSUE_URL="https://github.com/jeff-gitcode/crewai-demo/issues/NUMBER"
gh project item-add 2 --owner jeff-gitcode --url "$ISSUE_URL" --format json
gh project item-list 2 \
  --owner jeff-gitcode \
  --format json \
  --limit 100 \
  --jq '.items[] | select(.content.url == env.ISSUE_URL)'
```

Verify and record:

- exact issue number and URL
- exact Project item ID
- initial status is `Backlog`
- no `sdlc-automation` label if local implementation owns execution

Update the checkpoint:

```text
docs/sdlc/notes-api-checkpoint.md
```

Record the exact backlog authority, repository, project, item, and scope.

## 6. Move the card to Ready

Before mutation, inspect the item:

```sh
gh project item-list 2 \
  --owner jeff-gitcode \
  --format json \
  --limit 100 \
  --jq '.items[] | select(.content.url == env.ISSUE_URL)'
```

Confirm `Backlog`, the plan approval, and one execution owner. Use the actual
Project, field, item, and option IDs:

```sh
gh project item-edit \
  --id ITEM_ID \
  --project-id PROJECT_ID \
  --field-id STATUS_FIELD_ID \
  --single-select-option-id READY_OPTION_ID
```

Re-read and require `status == Ready`.

## 7. Start implementation

Move `Ready -> In progress` only when implementation actually starts. Re-read
and verify the status.

Implement test-first changes in the isolated worktree:

- `app/models.py`: `Note`, `NoteCreate`, `NoteUpdate`
- `app/store.py`: `NoteStore`
- `app/main.py`: `/notes` routes and Notes app title
- `tests/test_api.py`
- `tests/test_store.py`
- isolated README, CONTRIBUTING, workflow, and container naming

Safety rules:

- do not edit the active checkout
- do not push the detached worktree
- do not enable the GitHub poller for this local item
- do not copy the isolated implementation into `master` without separate
  approval

## 8. Focused implementation checks

Run after each implementation slice:

```sh
cd "$CAMPAIGN_PATH"
uv run --locked pytest -q tests/test_api.py tests/test_store.py
uv run --locked ruff check app tests/test_api.py tests/test_store.py
uv run --locked ruff format --check app tests/test_api.py tests/test_store.py
```

If a check fails:

1. keep the card `In progress`
2. record the exact failure in the checkpoint
3. fix only the scoped issue
4. rerun the failed and affected checks
5. do not advance the card

## 9. Full verification

Run:

```sh
cd "$CAMPAIGN_PATH"
uv lock
uv run --locked ruff check app automation tests
uv run --locked ruff format --check app automation tests
uv run --locked pytest -q
uv run --locked pytest -q -m browser
set -o pipefail
uv export --locked --all-groups --no-hashes --no-emit-project \
  | uvx --from pip-audit==2.10.1 pip-audit -r /dev/stdin
docker build -t notes-api-campaign .
```

Required final evidence:

- tests pass, including positive-ID `422` behavior
- Playwright browser smoke test passes if the selected scope includes UI/browser
  verification (run it locally: `uv run --locked pytest -q -m browser` or
  `npm run e2e:test`; see the cloud deferral note below)
- Ruff lint and format pass
- dependency audit has no unresolved blocking vulnerability
- Docker image builds
- OpenAPI contains `/notes` and does not contain `/todos`

### Cloud verification deferral

TesterArmy cloud runs are deferred for one month (decided `2026-11-29`,
revisit `2026-12-29`). During this window:

- do not run `ta auth`, create a cloud project, or queue `ta tests run` /
  `ta discover`
- collect browser evidence locally with `uv run --locked pytest -q -m browser`
  or `npm run e2e:test`
- treat `npm run testerarmy:status` reporting `"authenticated": false` as
  expected, not a failure

Re-enable cloud coverage only after explicit authorization and a
cloud-reachable target URL (tunnel or deployed environment) is available.

## 10. Live smoke test

Choose an available port; never stop an unrelated service:

```sh
PORT=$(uv run --locked python -c \
  'import socket; s=socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1]); s.close()')
echo "$PORT"
uv run --locked uvicorn app.main:app \
  --host 127.0.0.1 \
  --port "$PORT" \
  --workers 1 \
  --no-access-log
```

In another terminal:

```sh
BASE_URL="http://127.0.0.1:$PORT"
curl -fsS "$BASE_URL/health"
curl -fsS -X POST "$BASE_URL/notes" \
  -H 'Content-Type: application/json' \
  -d '{"title":"Campaign","content":"Smoke verified"}'
curl -fsS "$BASE_URL/notes"
curl -fsS -X PATCH "$BASE_URL/notes/1" \
  -H 'Content-Type: application/json' \
  -d '{"content":"Campaign verified"}'
curl -sS -o /dev/null -w '%{http_code}\n' "$BASE_URL/notes/0"
curl -fsS -X DELETE "$BASE_URL/notes/1"
curl -sS -o /dev/null -w '%{http_code}\n' "$BASE_URL/notes/1"
```

Expected:

- health JSON
- successful create/list/update/delete
- `422` for ID `0`
- `404` after deletion

Stop only the campaign process and verify the port no longer responds. Record
the actual URL, commands, results, and process cleanup.

## 11. Move to In review

After all checks and smoke tests pass:

```sh
gh project item-edit \
  --id ITEM_ID \
  --project-id PROJECT_ID \
  --field-id STATUS_FIELD_ID \
  --single-select-option-id IN_REVIEW_OPTION_ID
```

Re-read and require `status == In review`.

## 12. Review

Create:

```text
docs/reviews/notes-api-review.md
```

Review:

- specification and acceptance criteria coverage
- security and public API behavior
- validation and error responses
- logging and secret exposure
- dependency and container risk
- test completeness
- residual POC limitations

If findings exist:

1. keep the card `In review`
2. record findings with severity and affected revision
3. fix the scoped issues
4. rerun affected and full checks
5. perform a final same-revision re-review

Do not return Go based on tests or a previous review of an older revision.

## 13. Move to Done

Only after final re-review returns Go:

```sh
gh project item-edit \
  --id ITEM_ID \
  --project-id PROJECT_ID \
  --field-id STATUS_FIELD_ID \
  --single-select-option-id DONE_OPTION_ID
```

Re-read and require `status == Done`.

`Done` means review evidence is complete. It does not mean deployed or accepted.

## 14. Acceptance

Request explicit user acceptance. Before recording it, reconcile:

- checkpoint
- review report
- issue and Project status
- PR/revision evidence if any
- smoke URL and cleanup evidence

Record:

```text
User acceptance:
Acceptance scope:
Remaining limitations:
Deployment authorization: not granted
```

If acceptance is withheld, keep the campaign incomplete and record the blocker.

## 15. Generate the Playwright replay

Do this only after the stages have run. The replay is evidence about a completed
run, never a substitute for running one.

### 15.1 Live stage replay

```sh
cd /path/to/active-checkout
uv run --locked python scripts/playwright_notes_runbook.py \
  --campaign-path "$CAMPAIGN_PATH" \
  --run-visual \
  --record-video-dir .e2e/notes-runbook \
  --evidence-output .e2e/notes-runbook/evidence.json
```

Add `--execute-kanban` only with explicit authorization; it performs real GitHub
mutations and refuses to run unless the approval string is exactly
`Jeff approves selected Playwright runbook replay scope`. Add
`--resume-issue-url <url>` to reuse an existing approved item instead of creating
a second one.

The header comment of `scripts/playwright_notes_runbook.py` names it as the
runbook replay harness; keep the runbook and the script in step when a stage is
added or renamed.

Expected artifacts:

- `.e2e/notes-runbook/evidence.json` with the command output, audit result,
  Docker build, browser smoke result, and process cleanup
- `.e2e/notes-runbook/*.webm` from the recorded context, plus
  `replay-complete.png`
- a printed JSON summary whose `base_url` is the port the smoke test actually
  used

Convert the recording for sharing and confirm it is not blank or truncated:

```sh
ffmpeg -y -i .e2e/notes-runbook/<recording>.webm \
  -c:v libx264 -pix_fmt yuv420p .e2e/notes-runbook/notes-api-runbook.mp4
ffprobe -v error -show_entries format=duration,size \
  -of default=noprint_wrappers=1 .e2e/notes-runbook/notes-api-runbook.mp4
```

### 15.2 Transcript chat replay

Replay the recorded transcript of the run that followed this runbook, with the
stage narration from `docs/sdlc/notes-api-replay-stages.json`. Choose the session
directory first:

```sh
ls -t ~/.copilot/session-state | head
```

Then bound the replay to this run and record it:

```sh
uv run --locked python scripts/sdlc_chat_replay.py \
  --session ~/.copilot/session-state/<session-id> \
  --grep "notes api" --limit 200 \
  --stages docs/sdlc/notes-api-replay-stages.json \
  --speed 0.4 \
  --out .e2e/sdlc-chat/notes-api-run.html \
  --record-video-dir .e2e/sdlc-chat/raw \
  --screenshot .e2e/sdlc-chat/notes-api-run.png
```

Use `--since`/`--until` instead of `--grep`/`--limit` when the session contains
other work; the timestamp window is inclusive and is the reliable way to isolate
one run. Raise `--limit` past the number of chat items in the window: the default
80 truncates the replay, and any stage whose evidence falls outside the slice then
fails with `--stages match found nothing`.

`tests/fixtures/notes-api-sdlc-events.jsonl` is the recorded campaign window
(09:26-09:54 UTC on 2026-11-28) with message bodies trimmed and secrets redacted.
The contract tests replay it, so the anchors are validated against a real
transcript instead of one built from the manifest itself. When the runbook changes
in a way that changes what a run leaves behind, recapture the window and update
the anchors and the Replay capture table together.

Manifest rules:

- `match` is a case-insensitive regex resolved against the first chat item whose
  text, model, tool name, or tool title contains it. Anchors are the evidence
  strings in the Replay capture table.
- `index` is a non-negative integer that places the message before that chat
  item, or the string `"end"` to append it after the last one, in file order.
- An entry needs a non-empty `stage`, and exactly one of `index` or `match`.
- An anchor that finds nothing exits with `--stages match found nothing`, which
  means the run did not actually produce the artifact the stage claims. Fix the
  run or the anchor; never delete the narration to make the replay pass.

### 15.3 Verify the replay

Replay the printed counts, not just the video:

```sh
ffprobe -v error -show_entries format=duration,size \
  -of default=noprint_wrappers=1 .e2e/sdlc-chat/notes-api-run.mp4
```

Require:

- `assistant` count is at least the number of stage messages in the manifest
- `stages` count equals the manifest length, and `tools` is non-zero
- the final progress shows the expected chat item count
- sampled frames are distinct and non-blank, for example
  `ffmpeg -ss 5 -i <file> -frames:v 1 /tmp/frame.png`

This pipeline is exercised end to end by
`uv run --locked pytest -q tests/test_notes_runbook_e2e.py`: it replays the
recorded campaign window in Chromium and asserts every stage renders in run order,
tool results render, an inline payload stays text, and the video and screenshot
are written. `tests/test_notes_runbook_contract.py` keeps the runbook, the live
harness, the manifest, and the recorded transcript from drifting apart, including
that anchors resolve in chronological order.

Record the replay paths, the verified URL and port, the counts, and any anchor
you had to adjust in the checkpoint. Replay artifacts live under `.e2e/`, which
is gitignored; copy a finished video outside the repository when it must be
shared.

## Failure and recovery

```mermaid
flowchart TD
    F[Failure] --> Scope{Which stage?}
    Scope -->|Before mutation| R1[Preserve current state and correct evidence]
    Scope -->|Card mutation failed| R2[Re-read card, record pending transition]
    Scope -->|Ambiguous dispatch| R3[Stop and reconcile manually]
    Scope -->|Tests failed| R4[Keep In progress and rerun]
    Scope -->|Review conditional or no-go| R5[Keep In review]
    Scope -->|Smoke failed| R6[Stop campaign process and fix blocker]
    R1 --> Resume[Resume from verified current state]
    R2 --> Resume
    R3 --> Resume
    R4 --> Resume
    R5 --> Resume
    R6 --> Resume
```

Never retry a GitHub mutation or agent dispatch based only on a checkpoint.
Re-read live state first.

## Cleanup

After completion:

```sh
# Ensure the smoke process is stopped.
# Confirm no campaign-owned listener remains.
git -C "$CAMPAIGN_PATH" status --short
```

Keep the isolated worktree if its artifacts are needed as evidence. Remove it
only with separate authorization:

```sh
git worktree remove "$CAMPAIGN_PATH"
```

Rollback for this campaign is disposal of the isolated worktree; it does not
revert or modify the published Todo application.

## Completion checklist

- [ ] Base revision and active-checkout state recorded
- [ ] Specification approved
- [ ] Implementation plan approved
- [ ] Backlog authority explicitly recorded
- [ ] One issue and one Project item verified
- [ ] `Backlog -> Ready -> In progress -> In review -> Done` verified
- [ ] 53+ relevant tests pass, including positive-ID `422` behavior
- [ ] local browser verification passes (`pytest -m browser` or `npm run e2e:test`)
- [ ] no TesterArmy cloud authentication or cloud run performed (deferred)
- [ ] Ruff lint and format pass
- [ ] dependency audit passes
- [ ] Docker build passes
- [ ] live smoke checks pass on the recorded actual URL
- [ ] smoke process is stopped
- [ ] final same-revision review is Go
- [ ] security findings are fixed and re-reviewed
- [ ] explicit POC acceptance is recorded
- [ ] Playwright live stage replay recorded, or the deferral is recorded
- [ ] transcript chat replay uses `docs/sdlc/notes-api-replay-stages.json` with every anchor resolved
- [ ] replay counts and a sampled frame are verified, and the paths are recorded
- [ ] no deployment or credential mutation occurred
