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
