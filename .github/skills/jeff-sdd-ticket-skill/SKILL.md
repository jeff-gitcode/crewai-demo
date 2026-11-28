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

## Workflow

1. Use `jeff-explore-code-skill` for repository and impact discovery.
2. Generate or reuse:
   - current-state spec
   - target-state spec
   - gap analysis
   - implementation plan
3. Use `jeff-project-generator-skill` to create and link the ticket.
4. Set status to `Backlog` unless Jeff specifies another status.
5. Add Priority and Size fields only when the project contains those fields.
6. Verify the issue URL and Kanban item.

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

Create an issue in the repository:

```powershell
gh issue create --repo OWNER/REPOSITORY --title "[SDD] FEATURE" --body "TICKET_BODY"
```

Add it to the project:

```powershell
gh project item-add PROJECT_NUMBER --owner OWNER --url ISSUE_URL
```

Do not create a public issue or expose private implementation details unless the repository and ticket scope authorize it.

## Verification

- issue exists and title matches
- acceptance criteria are testable
- specification and implementation plan links are valid
- project item exists
- status is intended
- priority and size are valid
- no secret or credential is present
