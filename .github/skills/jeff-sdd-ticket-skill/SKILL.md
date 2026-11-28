---
name: jeff-sdd-ticket-skill
description: Use when Jeff asks to create an SDD ticket, feature ticket, implementation ticket, epic/story breakdown, or backlog issue grounded in repository discovery and specifications. Generate problem, requirements, acceptance criteria, technical design, test plan, migration, rollout, risks, tasks, and GitHub Project/Kanban fields.
---

# Jeff SDD Ticket Skill

Create a specification-driven ticket that an engineer can implement without guessing.

## Inputs

Collect or derive:

- feature name
- repository
- problem statement
- target user
- current behavior
- target behavior
- acceptance criteria
- affected components
- test scope
- deployment scope
- project number
- priority and size

Do not invent repository, project, or environment details.
Distinguish confirmed behavior from missing evidence: an unmentioned field, response, persistence requirement, or permission is not proof that it is absent or forbidden.

## Workflow

1. Determine whether Jeff requested a draft, a repository issue, and/or a project item. A draft-only request does not authorize GitHub mutations; an issue request alone does not authorize adding it to a project.
2. Use `jeff-explore-code-skill` for repository and impact discovery.
3. Generate or reuse:
   - current-state spec
   - target-state spec
   - gap analysis
   - implementation plan
4. For a draft, return the ticket without creating an issue or project item. For a requested issue, create it in the confirmed repository. Only add it to a project when requested and the owner and project number are known; use `jeff-project-generator-skill` for project operations.
5. If a project item is requested, set status to `Backlog` unless Jeff specifies another status. Add Priority and Size only when those fields exist and values are supplied or agreed.
6. Verify the draft's acceptance criteria and evidence; verify the issue URL and project item only when those were created.

## Ticket template

```markdown
# [SDD] Feature name

## Problem
What is broken or missing?

## Goal
What observable outcome is required?

## Scope
In scope:
Out of scope:

## Current State
Repository-grounded summary.

## Target State
Behavior and architecture summary.

## Functional Requirements
- FR-1:

## Non-Functional Requirements
- security:
- performance:
- reliability:
- observability:

## Acceptance Criteria
- [ ] AC-1:

## Technical Design
- API/UI changes:
- data changes:
- dependencies:
- affected files:

## Implementation Tasks
- [ ] Task:

## Test Plan
- unit:
- integration:
- E2E:
- security:

## Migration
- source:
- target:
- rollback:

## Deployment
- target environment:
- CI/CD:
- image or artifact:
- smoke tests:

## Risks
- risk, impact, mitigation

## Open Decisions
- decision and required owner

## Evidence
- discovery:
- spec:
- plan:
```

## GitHub creation

Only when issue creation was requested, create an issue in the confirmed repository:

```sh
gh issue create --repo OWNER/REPOSITORY --title "[SDD] FEATURE" --body "TICKET_BODY"
```

Only when project linkage was requested, add it to the confirmed project:

```sh
gh project item-add PROJECT_NUMBER --owner OWNER --url ISSUE_URL
```

Do not create a public issue or expose private implementation details unless the repository and ticket scope authorize it.

## Verification

- acceptance criteria are testable
- referenced specification and implementation plan links are valid
- issue exists and title matches, if created
- project item and requested field values are correct, if created
- no secret or credential is present
