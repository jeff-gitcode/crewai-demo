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

Run `gh auth status` and request only the scopes required by the task. Project operations require `project`; add `repo` only when the requested repository or issue operation requires it, and `read:org` only when organization lookup requires it. Refresh only missing scopes. For project-only work:

```sh
gh auth refresh -h github.com -s project
```

For other required scopes, refresh only that missing scope (for example, `gh auth refresh -h github.com -s repo`). Add `read:org` only when a specific organization lookup or access check requires it.

Complete device authorization interactively. Do not ask the user to share a token or secret.

For repository operations, confirm that the repository exists:

```sh
gh repo view OWNER/REPOSITORY --json nameWithOwner,visibility,url
```

If it does not exist and the user explicitly requested creation:

```sh
gh repo create OWNER/REPOSITORY --public --source LOCAL_PATH --remote origin
# Use --private instead of --public only when private visibility was explicitly selected.
```

Do not add `--push` unless the user explicitly asked to publish local commits and the repository state and commits to be pushed have been confirmed. Project visibility and repository visibility are separate choices.

## Create the project

Create a user project:

```sh
gh project create --owner OWNER --title "PROJECT_TITLE" --format json
```

For a repository project, still start with the owner-level project and link it afterward.

Set visibility:

```sh
gh project edit NUMBER --owner OWNER --visibility PUBLIC
# Use PRIVATE instead only when private visibility was explicitly selected.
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

The Status field is built-in and may not be deleted. Inspect its field ID, current options, and any item values before changing it. Update it in place with the `updateProjectV2Field` GraphQL mutation and `singleSelectOptions`; the supplied options replace the existing list. Preserve each retained option's existing ID so items keep their status values. Do not remove or rename an option that is in use without confirming the impact with Jeff.

```graphql
mutation($fieldId: ID!, $options: [ProjectV2SingleSelectFieldOptionInput!]!) {
  updateProjectV2Field(input: {fieldId: $fieldId, singleSelectOptions: $options}) {
    projectV2Field {
      ... on ProjectV2SingleSelectField {
        id
        name
        options { id name }
      }
    }
  }
}
```

### Planning fields

Create these fields when absent:

- `Priority`: `P0`, `P1`, `P2`
- `Size`: `XS`, `S`, `M`, `L`, `XL`
- `Estimate`: Number
- `Start date`: Date
- `Target date`: Date

Use:

```sh
gh project field-list NUMBER --owner OWNER --format json
```

Create only missing fields:

```sh
gh project field-create NUMBER --owner OWNER --name "Priority" --data-type SINGLE_SELECT --single-select-options "P0,P1,P2"
gh project field-create NUMBER --owner OWNER --name "Size" --data-type SINGLE_SELECT --single-select-options "XS,S,M,L,XL"
gh project field-create NUMBER --owner OWNER --name "Estimate" --data-type NUMBER
gh project field-create NUMBER --owner OWNER --name "Start date" --data-type DATE
gh project field-create NUMBER --owner OWNER --name "Target date" --data-type DATE
```

GitHub API behavior or GraphQL schema may change. Inspect the field list and verify the resulting configuration instead of assuming a command succeeded.

## Configure Board view

List views:

```sh
gh api graphql -f query='query($projectId:ID!) { node(id:$projectId) { ... on ProjectV2 { views(first:20) { nodes { id name layout } } } } }' -f projectId='PROJECT_NODE_ID'
```

For the default view:

```sh
gh api graphql -f query='mutation($viewId:ID!) { updateProjectV2View(input:{viewId:$viewId, name:"Kanban", layout:BOARD_LAYOUT}) { __typename } }' -f viewId='VIEW_NODE_ID'
```

Supported layouts are `BOARD_LAYOUT`, `TABLE_LAYOUT`, and `ROADMAP_LAYOUT`.

Prefer one named Kanban view. If additional views were intentionally configured, do not delete them unless the user requested cleanup.

## Link to repository

```sh
gh project link NUMBER --owner OWNER --repo OWNER/REPOSITORY
```

Verify:

```sh
gh project view NUMBER --owner OWNER --format json
gh project field-list NUMBER --owner OWNER --format json
```

## Create backlog items

Only create backlog items when explicitly requested or from an approved backlog source.

For draft items:

```sh
gh project item-create NUMBER --owner OWNER --title "ITEM_TITLE"
```

For repository issues:

```sh
gh issue create --repo OWNER/REPOSITORY --title "ITEM_TITLE" --body "ITEM_BODY"
```

Then add existing issues or pull requests to the project:

```sh
gh project item-add NUMBER --owner OWNER --url ISSUE_OR_PR_URL
```

For a one-off Status update, inspect the project and item first, then use their node IDs and the Status field and option IDs:

```sh
gh project item-edit --id ITEM_ID --project-id PROJECT_ID --field-id STATUS_FIELD_ID --single-select-option-id OPTION_ID
```

Re-read the item to verify the update. For other field types, use `gh project item-edit --help` to select the appropriate value flag.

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
