---
name: jeff-project-generator-skill
description: Use when Jeff asks to create or configure a GitHub Project, Kanban board, repository backlog, project fields, or project-to-repository link. Covers GitHub authentication, public/private projects, Board views, Kanban status columns, backlog setup, and verification through gh CLI.
---

# Jeff GitHub Project Generator

Create and configure GitHub Projects as reproducible Kanban boards for a repository.

## Confirm intent

Before changing GitHub:

- Confirm the owner. Default to `jeff-gitcode` for Jeff unless another owner is explicit.
- Confirm the repository name and owner/name pair.
- Confirm project visibility: `PUBLIC` or `PRIVATE`.
- Confirm the project title.
- Confirm whether the project should be linked to the repository.
- Confirm whether backlog items should be created or only the board scaffold.

Do not ask for details already supplied or infer an owner/repository.

## Preconditions

Run `gh auth status`.

Require the `project`, `repo`, and, if needed, `read:org` scopes. If project scope is missing, run:

```powershell
gh auth refresh -h github.com -s project,repo,read:org
```

Complete device authorization interactively. Do not ask the user to share a token or secret.

For repository operations, confirm that the repository exists:

```powershell
gh repo view OWNER/REPOSITORY --json nameWithOwner,visibility,url
```

If it does not exist and the user explicitly requested creation:

```powershell
gh repo create REPOSITORY --public|--private --source LOCAL_PATH --remote origin --push
```

Only push local files after the repository state and commit are confirmed.

## Create the project

Create a user project:

```powershell
gh project create --owner OWNER --title "PROJECT_TITLE" --format json
```

For a repository project, still start with the owner-level project and link it afterward.

Set visibility:

```powershell
gh project edit NUMBER --owner OWNER --visibility PUBLIC|PRIVATE
```

Return the project number, title, URL, visibility, and owner.

## Configure the standard Kanban

Use this standard unless Jeff requests a different template:

### Status columns

- Backlog
- Ready
- In progress
- In review
- Done

The Status field is built-in and may not be deleted. Update it in place with GitHub GraphQL.

### Planning fields

Create these fields when absent:

- `Priority`: `P0`, `P1`, `P2`
- `Size`: `XS`, `S`, `M`, `L`, `XL`
- `Estimate`: Number
- `Start date`: Date
- `Target date`: Date

Use:

```powershell
gh project field-list NUMBER --owner OWNER --format json
```

Create only missing fields:

```powershell
gh project field-create NUMBER --owner OWNER --name "Priority" --data-type SINGLE_SELECT --single-select-options "P0,P1,P2"
gh project field-create NUMBER --owner OWNER --name "Size" --data-type SINGLE_SELECT --single-select-options "XS,S,M,L,XL"
gh project field-create NUMBER --owner OWNER --name "Estimate" --data-type NUMBER
gh project field-create NUMBER --owner OWNER --name "Start date" --data-type DATE
gh project field-create NUMBER --owner OWNER --name "Target date" --data-type DATE
```

GitHub API behavior or GraphQL schema may change. Inspect the field list and verify the resulting configuration instead of assuming a command succeeded.

## Configure Board view

List views:

```powershell
gh api graphql -f query='query($projectId:ID!) { node(id:$projectId) { ... on ProjectV2 { views(first:20) { nodes { id name layout } } } } }' -f projectId='PROJECT_NODE_ID'
```

For the default view:

```powershell
gh api graphql -f query='mutation($viewId:ID!) { updateProjectV2View(input:{viewId:$viewId, name:"Kanban", layout:BOARD_LAYOUT}) { __typename } }' -f viewId='VIEW_NODE_ID'
```

Supported layouts are `BOARD_LAYOUT`, `TABLE_LAYOUT`, and `ROADMAP_LAYOUT`.

Prefer one named Kanban view. If additional views were intentionally configured, do not delete them unless the user requested cleanup.

## Link to repository

```powershell
gh project link NUMBER --owner OWNER --repo OWNER/REPOSITORY
```

Verify:

```powershell
gh project view NUMBER --owner OWNER --format json
gh project field-list NUMBER --owner OWNER --format json
```

## Create backlog items

Only create backlog items when explicitly requested or from an approved backlog source.

For draft items:

```powershell
gh project item-create NUMBER --owner OWNER --title "ITEM_TITLE"
```

For repository issues:

```powershell
gh issue create --repo OWNER/REPOSITORY --title "ITEM_TITLE" --body "ITEM_BODY"
```

Then add existing issues or pull requests to the project:

```powershell
gh project item-add NUMBER --owner OWNER --url ISSUE_OR_PR_URL
```

Set fields with `gh project item-edit` only after inspecting its current help/schema and confirming the project field IDs and item IDs.

## Required verification

Before concluding:

- Confirm authentication and required scopes.
- Confirm repository existence and visibility.
- Confirm project number, title, visibility, and URL.
- Confirm Board layout and Kanban view name.
- Confirm Status has the intended columns.
- Confirm Priority and Size fields exist with the intended options.
- Confirm date and estimate fields if requested.
- Confirm repository link if requested.
- Confirm backlog item count and status values if items were created.
- Report partial failures and exact unresolved action.

## Guardrails

- Never print or expose GitHub tokens, cookies, device codes after authorization, or authentication storage.
- Device authorization is a user action; leave the login URL and code visible if required, and stop while waiting.
- Do not delete projects, views, fields, issues, or backlog items without explicit approval.
- Do not rename or replace existing project configuration unless requested.
- Do not create public repositories without explicit public visibility consent.
- Do not claim a project is linked or an item exists without command evidence.
- Preserve existing board items and configuration unless the task explicitly authorizes cleanup.
