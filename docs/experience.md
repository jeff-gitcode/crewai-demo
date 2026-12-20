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

## CrewAI SDLC POC and E2E Session Lessons (2026-12-20)

- Separate deterministic tests from real execution. Unit/flow tests can inject fake stage runners, but E2E must use real CLI processes, real persisted state, real validation commands, and a real API server. Never claim a real LLM kickoff without a credential and recorded evidence.
- A "passed" run with all tests skipped is not a pass. Read the per-test results, not only the run status and exit code.
- Plan snippets are hypotheses, not truth. Verify against installed library APIs before implementing: e2e `Locator` has no `.locator()` method, Swagger UI operations start collapsed, and the real e2e report has `titlePath` but no `title`.
- Iterate from failure traces instead of weakening assertions. Selector and prompt fixes are legitimate; removing beats or end-state checks is not.
- Make assertions non-vacuous. Check attachment sources actually exist, assert Allure names derived from `titlePath`, capture the created resource id from its response instead of hardcoding `1`, and assert final API state so a silent 404 fails the journey.
- Defense-in-depth in generated artifacts: reject unparseable step timestamps, flatten multi-line subtitle labels, redact text before writing VTT/Allure JSON, and ignore output files whose copy failed.
- Reviewers can be wrong. A quality reviewer claimed CrewAI drops `extra_headers`; a live probe proved the opposite (with headers the Go endpoint returns `OK`, without it returns `MissingSessionID`). Push back with executable evidence, then add a regression test for the real contract.
- Credential plumbing matters more than credential presence. Device-code login and API keys are different mechanisms; User-scope environment variables are not inherited by already-running tool shells; always verify scope with a masked length/prefix check.
- Never print or persist secrets. Read key files with masking, set env vars in-process for a single command, and scan generated docs/artifacts for key patterns before claiming completion.
- OpenCode Console Go requires a stable `x-opencode-session` header and a non-generic user agent. CrewAI 1.15.54 stores `extra_headers` in `additional_params` and forwards them at call time; `default_headers` is a different, client-level mechanism.
- ffmpeg is not installed on this host, but `ffmpeg-static` supplies a dev-only binary. WebVTT can be muxed into an MP4 `mov_text` track; keep the original WebM and VTT as attachments too.
- `allure generate --clean` clears only the report output directory, not `allure-results/`. Delete stale results before a fresh recording or old tests reappear in the report.
- Windows temp ACLs and transient `os.replace` file locks cause intermittent pytest failures. Use a known-writable basetemp and retry before attributing failures to the change.
- Parallel subagents editing one worktree interleave commits. Stage with explicit file lists (`git commit --only <path>`) so another agent's work is not swept into a commit.
- Two-stage task reviews (spec compliance, then code quality) catch different defects: spec review catches missing requirements, quality review catches vacuous tests and schema mismatches. Fix findings with the same implementer, then re-review.
- Write the design doc and plan before implementation, and keep them updated when code must deviate. A design that says "subtitles next to the video" must be corrected when the reporter actually writes them into `allure-results/`.
- No completion claim without fresh verification output: unit tests, E2E tests, report generation, artifact inspection, and secret scan all need to be run and read before reporting success.