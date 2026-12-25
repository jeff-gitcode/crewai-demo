---
name: jeff-feature-implementation-skill
description: Use when Jeff requests a code feature, refactor, migration, or end-to-end implementation in a repository. Runs a disciplined delivery workflow: understand requirements, inspect architecture and impact with code knowledge tools first, create a spec and implementation plan, implement the smallest complete change, add or update tests, and produce a review report. Use for feature requests, bug fixes, coding tasks, PR preparation, and cross-stack delivery involving API, UI, database, infrastructure, or CI/CD.
---

# Jeff Feature Implementation Skill

Deliver repository changes as a traceable package rather than as direct, unguided edits.

## Workflow

1. **Understand the request**
   - Extract the user story, target behavior, constraints, affected environments, and acceptance criteria.
   - Separate explicit requirements from assumptions.
   - If essential behavior or a design choice is ambiguous and has more than one reasonable outcome, ask one concise, structured question before implementation.

2. **Inspect the code knowledge layer**
   - Start with `codegraph-codegraph_explore` for symbols, call paths, dependencies, and likely impact.
   - Use targeted file and symbol searches rather than reading the whole repository.
   - For an unfamiliar or substantial repository change, inspect the relevant architecture and existing patterns before proposing a design.
   - Do not claim repository-wide impact without evidence.

3. **Create the specification**
   - Write or update a spec using the available OpenSpec workflow when the repository has one.
   - Otherwise create a concise delivery package in the repository or session workspace.
   - The spec must define requirements, acceptance criteria, affected components, out-of-scope behavior, data/API changes, security boundaries, migration needs, and test strategy.

4. **Plan and implement**
   - Use a focused implementation plan before editing multi-file or risky changes.
   - Follow existing naming, formatting, project structure, and test conventions.
   - Make the smallest complete change that satisfies the acceptance criteria.
   - Do not bypass validation, migrations, configuration, or existing abstractions merely to reduce edit count.
   - For bug fixes, establish the failing behavior or test first when practical.

5. **Test and verify**
   - Update or add focused tests that cover the behavior and meaningful edge cases.
   - Run the smallest test or build command covering the change, then escalate only when needed.
   - Verify the exact acceptance criteria and required output shape.
   - When changing media, reporting, or generated artifacts, verify the rendered output itself (browser screenshot, video frame extraction, audio `volumedetect`, Allure report page) — not just test exit codes.
   - Never describe a change as passing without command evidence.

6. **Review**
   - Inspect the final diff for correctness, regressions, security, performance, architecture, coding standards, and missing test coverage.
   - Report resolved issues and any remaining limitations plainly.
   - Do not silently change scope or hide validation failures.

## Delivery package

For substantial requests, produce these artifacts where appropriate:

```text
001-requirement.md
002-impact-analysis.md
003-spec.md
004-implementation-plan.md
005-pr-draft.md
006-review-report.md
```

Keep artifacts in the repository's existing planning or documentation location. Otherwise use `outputs/specs`, `outputs/plans`, `outputs/prs`, and `outputs/reviews` in the workspace, or a session artifact if the files are not meant for the repository.

For small tasks, do not create six documents. A brief in-place summary is sufficient when the work is obvious and limited.

## Required output

Lead with the result:

1. **Outcome**: what changed or what is blocked.
2. **Meaningful details**: affected files, behavior, and accepted tradeoffs.
3. **Verification**: exact commands and outcomes.
4. **Residual risk**: known limitations or follow-up work.

For a PR draft, include a title, summary, test plan, and migration/deployment notes when applicable.

## Guardrails

- Use repository evidence before changing code.
- Preserve existing behavior outside the requested scope.
- Do not generate secrets or commit credentials.
- Do not claim a commit, merge, deployment, or PR was created unless the operation actually succeeded.
- For destructive or consequential operations, verify authorization and use a targeted, explicit action.
- Keep outputs concise and actionable; put detailed evidence in the relevant artifact rather than in the final response.
