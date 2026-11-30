# GitHub Projects and User-Level Skill Lessons

## Session Lessons

- GitHub Projects require a separate `project` OAuth scope. Repository, issue, and pull-request permissions do not grant access to Projects.
- Use `gh auth status` before Project operations and `gh auth refresh -h github.com -s project,repo,read:org` when project permissions are missing.
- GitHub Projects API changes can lag behind CLI help or GraphQL examples. Inspect field lists, view layouts, and schema responses, then verify after every mutation.
- A Project is created as an owner-level resource. A repository link is separate and requires the exact `owner/repository` name.
- A local folder is not automatically a Git repository or a GitHub repository. Initialize, commit, create the remote, and push before linking a Project to a repository.
- Public visibility requires explicit user consent. Project visibility and repository visibility are independent settings.
- GitHub Projects usually includes built-in `Status`, `Title`, `Assignees`, and repository-related fields. The built-in Status field should be updated in place, not deleted.
- A Board view is a layout, not just a Status field. Configure both the Board layout and named columns to produce a usable Kanban.
- Use stable defaults for a reusable Kanban:
  - Columns: Backlog, Ready, In progress, In review, Done
  - Priority: P0, P1, P2
  - Size: XS, S, M, L, XL
  - Estimate: Number
  - Start date: Date
  - Target date: Date
- Create missing custom fields instead of assuming they exist. Verify field names, IDs, options, and counts after creation.
- View mutation APIs can provide a project view already initialized as TABLE_LAYOUT or BOARD_LAYOUT. Rename and convert only the requested default view unless existing views require deliberate cleanup.
- Preserve existing project items and configuration unless the user explicitly requests deletion or replacement.
- Never expose or request GitHub tokens. Device authentication must be completed by the user in the browser.
- Do not claim repository creation, project creation, visibility changes, view conversion, repository linking, or backlog additions until command output confirms success.
- Report partial failures explicitly: for example, distinguish successful project creation from a missing repository or an unsupported GraphQL field operation.
- Repeatable workflows should become user-level skills. A skill should capture triggering phrases, required permissions, idempotent setup steps, GraphQL/CLI fallbacks, verification criteria, and destructive-action guardrails.

## SDLC POC Lessons

- Confirm scope, persistence, acceptance criteria, and approval gates before implementation. A local in-memory POC does not imply a production deployment, and its data loss on restart must be explicit.
- Distinguish passing local tests from a verified GitHub Actions run. Inspect CI annotations even on successful runs and report pre-existing or nonblocking warnings accurately.
- A skill can update an explicitly selected Kanban item while it runs, but a manual card move does not trigger an agent without separate, verified automation. Ticket creation, project linkage, and consequential GitHub actions require their respective authorization.
- A local POC can be accepted without deployment when its selected stages and acceptance criteria are satisfied. Record the user's explicit acceptance; tests, CI, review, and merge do not themselves imply acceptance.
- Check the requested port before starting a local service. Never stop an unrelated process to free it; choose an available port when permitted, verify readiness and smoke tests, and report the actual URL.
- Preserve unrelated worktree changes when committing. Review and stage only the intended files or hunks, verify the pushed commit and CI, and keep the checkpoint consistent with observed evidence.
- A hosted project poller can safely implement a manual-card trigger when the repository, project, label, approval, enablement switch, and credential boundary are all explicit. Read-only Project polling should be smoke-tested before activation, but mock tests alone do not prove live card movement.
- During the live POC, an approved `Ready` item was assigned to Copilot and moved to `In progress`; a second poll made no duplicate assignment or revision claim. Record these as separate assignment, idempotency, and board-transition checks.
- Copilot assignment is an action with side effects, not a no-op: it can open a draft PR even when implementation output is deliberately excluded. A draft or no-file PR must remain `In progress` until it becomes a valid linked, non-draft PR with verified CI.
- Validate checkout prerequisites as part of hosted automation delivery. Tracked gitlinks without matching `.gitmodules` entries failed the live workflow before the poller ran; verify all gitlinks, not only the first failing path.
- Closing an issue can move a Project card to `Done` through GitHub's own behavior. Do not treat that transition as evidence of an SDLC review `Go`; distinguish built-in Project automation from the repository poller's verified review path.
- Keep workflow activation reversible with a repository variable kill switch. Long-running use requires dedicated least-privilege credentials rather than reusing a broad interactive OAuth token.
- A step-by-step POC run skipped both the backlog ticket and the deployment stages without recording a decision. Skipping is allowed, silence is not: record `Backlog decision:` and `Deployment decision:` in the checkpoint with the reason and the re-entry condition, and repeat them under `Remaining Decisions`, so a resume cannot mistake a skipped stage for a completed one.
- Scope a transcript replay by event timestamp, not by item count. An item-count slice showed only discovery and specification of a 358-item SDLC run and made a completed run look unfinished; `--since`/`--until` bound the replay to the run's own start and handoff, which keeps unrelated work out of the recording too.

## Playwright Replay Lessons

- A replay must be built from a dedicated run, not a working session. Chat history from a long session mixes unrelated requests, so a replay of it looks like noise; a short isolated run produces a chat whose every bubble belongs to the feature.
- A tool log is not a replay. Recording raw tool calls and results produced a wall of JSON that proved nothing to a viewer; the fix was to render stage narration as assistant chat messages between the real tool cards, so the recording reads as a conversation that explains what the run proved.
- Stage bands rendered as separate UI chrome look like instrumentation. Narrating each stage inside the assistant's own voice keeps one continuous chat and still shows which evidence arrived when.
- Every embedded transcript is hostile input. A replayed tool result contained `</script>` (a real test fixture in this repository), which terminated the inline page script early and broke the replay with `TypeError: window.addUser is not a function`; serializing JSON into HTML requires escaping `</` as `<\/` and a regression test that counts `</script>` occurrences.
- Hand-counted replay anchors do not survive a re-run. An `index` points at a chat item that moves as soon as the run makes one more or one fewer tool call, so narration silently lands on the wrong evidence; anchoring each stage to an evidence regex (`match`) with `"end"` for closing dispositions keeps the manifest valid across runs.
- An anchor that cannot find its evidence must fail loudly. When `--stages match found nothing` fires, the run did not produce the artifact the narration claims; deleting the narration to make the replay pass converts a missing stage into a fake completed one.
- Replay narration is a claim about what happened. A bubble saying the specification gate passed is only true if the gate was recorded; the checkpoint's `Backlog decision:` and `Deployment decision:` fields are what make the deferred bubbles honest instead of implying skipped work.
- Bound a replay by event timestamp, not by item count. An item-count slice showed only discovery and specification of a 358-item run and made a completed run look unfinished.
- Verify a recording by counts and frames, not by the file existing. A non-zero-length video can be a blank page or a frozen first frame; render counts from `page.evaluate`, `ffprobe` duration and size, and sampled frames with distinct colour counts are cheap proof.
- A runbook and its replay harness drift apart unless the mapping is written down. The campaign runbook and the Playwright harness existed without either referencing the other, so the documented stages could never have produced the recorded stage names; a stage table plus a manifest whose anchors are the runbook's evidence strings keeps them coupled.
- Different replay modes answer different questions. A transcript chat replay shows what the agent actually did and cannot fabricate reasoning; a live stage replay re-executes checks and proves they still pass. Publishing one as evidence for the other misrepresents both.
- Video delivery in WSL2 needs one working path, tested once. `explorer.exe <path>` returned failure and opened nothing, while `cp` into `/mnt/c/Users/Public/` followed by `cmd.exe /c start "" "C:\..."` launched the player; verifying the player process is the only way to know it worked.
- Record the recording's own configuration. A viewport that differs from `record_video_size` produces scaled or cropped output, and a headless context without an explicit size yields a video whose text is unreadable at normal zoom.

- A passing E2E assertion on the run log does not prove the recording. A green test coexisted with a video that showed a different viewer version and a stalled replay, so review sampled frames from the exact file the run reports in its trace, not whichever video is newest on disk.
- Commit each validated viewer state before changing it further. Undoing an untested restyle meant hand-reversing edits because no commit captured the working state.
- Run a long browser replay with output to a log file and check it early. A hung capture ran for about ten minutes before anyone looked.
- Study the reference recording before restyling from screenshots. The behaviour (composer, typed replies, working state, stage timing) is only visible in motion; a still screenshot shows layout but not the flow.

## Runbook Verification and MCP Lessons

- A document that contradicts itself is a defect, and rendering it is how you find it. The Add Notes API chat runbook declared five gates in its mode table but marked eight `STOP` markers in its steps table: the implementation review was counted twice (once for the stage, once more as "before CI/CD") and CI evidence had been promoted to a human gate. Its own browser test found this; reading the Markdown had passed over it several times.
- Render the deliverable and assert against the rendered page, not the source. Two real defects only appeared after Markdown became HTML: the gate count above, and a stylesheet rule for `h3.step` that never matched anything because step anchors render as `h2`. A document is delivered in its rendered form, so that is the form to test.
- Mutation-check a documentation test, or it only proves the file exists. Dropping a gate, deleting a step row, breaking a relative link, and renaming a mandatory heading each had to turn the suite red; `6 passed` on its own says nothing about whether an assertion bites.
- Normalize typography before comparing quoted text. Verifying 40 quoted runbook fragments against `events.jsonl` first reported 14 mismatches that were entirely curly-vs-straight apostrophes (`’` vs `'`); normalizing quotes on both sides turned 14 failures into 0.
- Declare every module the code imports. `markdown-it-py` worked only because `rich` pulled it in transitively, so the runbook viewer would have failed on a clean `uv run --locked` install; it became an explicit dev dependency.
- Locator assertions must be scoped and matched to the right block. `page.locator("h1")` counted 2 because the navigation sidebar has its own `h1`, `page.locator("pre").first` landed on a shell command block instead of the eight-heading report block, and a fenced code block split the Kanban route across two lines, so `inner_text` needed the wrapped lines joined before checking order.
- A transcript and a forward script are different artifacts with different obligations. A transcript states what the agent actually said and cannot fabricate reasoning; a forward script predicts what it will say. Neither is "better" without naming the purpose, and publishing one as evidence for the other misrepresents both.
- An MCP server is configured when its runtime is proven, not when its JSON is written. Playwright MCP failed twice before working: it defaults to the Chrome channel, which is absent on this machine, and `--browser chromium` additionally required `install-browser chrome-for-testing`. `file://` navigation is blocked by default, and screenshots are written to the working directory rather than the configured output directory, so probing with a real tool call is the only way to know.
- Pin an MCP server to the browser build it ships with. The Playwright server and the `chrome-for-testing` download are released together, so `@playwright/mcp@0.0.78` is pinned in `.mcp.json` and both are bumped together.
- A generic "continue" reply can loop forever at a final decision. The Copilot-in-ADE run repeated "Approve; continue." after the last gate while Copilot kept asking for "Accept POC" or "Deploy to <target>". Make the final reply explicit and configurable (`NOTES_FINAL_REPLY`), and stop the loop when the decision is unknown.
- Pin artifact paths in the agent prompt. Copilot derived `add-notes-api-*` names from the title, while the runbook required `notes-api-*`. The artifact check failed until the prompt listed the exact paths.
- Target the visible terminal. `.xterm` matches hidden instances, so use `.xterm:visible`.
- Check ADE pairing before a live run. The saved browser profile lost its pairing, and a new single-use code was needed.
- Clean up git worktrees in order. Remove the directory before `git worktree prune`, or stale registrations break `git worktree add`. Kill processes by numeric PID.
- A browser test can pass alone and fail in the full CI run. An earlier test left an asyncio loop running on the main thread, so the sync Playwright API refused to start. Run sync Playwright code in a worker thread so the result does not depend on test order.
- Squash-merged master history conflicts with the branch's own commits. Resolve by keeping both sides where the other side is empty, and take the superset version of files that exist on both sides.
- Name every required artifact in an agent prompt. The Copilot run skipped the CI workflow file because it treated that file as part of the push step.
- Check CI on the merge commit, not only on local runs. It caught the browser failure that local runs missed.
- `gh pr create` can fail on git ownership checks in WSL. The GitHub API (`gh api`) works without the local git check.
