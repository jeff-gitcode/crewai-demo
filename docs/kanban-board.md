If you only have a custom SDLC skill (for example in Copilot Studio, custom agent, or an internal AI workflow), then the key question is:

Can your custom skill call external APIs?

If yes, then you don't actually need MCP.

Simplest Architecture

AI Agent

   │

   ▼

Custom SDLC Skill

   │

   ▼

GitHub REST API / GraphQL API

   │

   ▼

GitHub Projects Board

Your skill can:

Read backlog items

Create issues

Update issue status

Move cards on Kanban board

Create PRs

Comment on issues

GitHub Project v2

Most modern GitHub Kanban boards are:

GitHub Projects (v2)

Columns are usually:

Backlog

Ready

In Progress

Review

Done

Internally they're stored as fields, not classic columns.

Your agent would:

GET project items

↓

Analyze work

↓

Update status field

↓

Move item to next state

Example SDLC Skill Actions

Create Work Item

User:

Create a task for implementing S3 storage.

Skill:

POST /repos/org/repo/issues

Result:

Issue #123

Title: Implement S3 storage

Then add it to the project.

Move to In Progress

User:

Start task #123

Skill:

mutation {

  updateProjectV2ItemFieldValue(...)

}

Status:

Backlog -&gt; In Progress

Complete Task

User:

Mark task #123 complete

Skill:

Issue Closed

Project Status = Done

Better Approach for SDLC

Instead of giving the agent direct Kanban access, expose your own backend.

Internal SDLC API

AI Agent

   │

   ▼

SDLC Service

   │

   ├── GitHub

   ├── Jira

   ├── Azure DevOps

   └── Planner

Endpoints:

POST /workitems

GET /workitems

POST /workitems/{id}/start

POST /workitems/{id}/complete

Benefits:

GitHub can change later

Easier security

Easier auditing

Skill logic remains stable

For Your AWS / Terraform Project

You could define custom skill functions like:

create_feature

create_bug

list_backlog

start_task

complete_task

create_pr

review_pr

deploy_dev

deploy_prod

Internally:

create_feature()

    -&gt; GitHub Issue

start_task()

    -&gt; Project Status = In Progress

create_pr()

    -&gt; Open Pull Request

complete_task()

    -&gt; Close Issue

    -&gt; Status = Done

This gives your SDLC agent a natural workflow while GitHub remains just the execution backend.

For a personal project, I'd recommend GitHub Projects v2 + a small SDLC API layer + GitHub GraphQL API rather than letting the skill talk directly to GitHub everywhere. It's cleaner and makes it easier later if you decide to switch to Azure DevOps, Jira, or Planner.