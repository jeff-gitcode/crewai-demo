# CrewAI Demo and SDLC Automation

A repository for experimenting with a FastAPI Todo service and a repository-driven software-delivery workflow. It combines a runnable local application, tests and CI, Copilot skills, specification artifacts, and guarded GitHub Project automation.

Licensed under the [MIT License](LICENSE).

## Clone

```sh
git clone --recurse-submodules https://github.com/jeff-gitcode/crewai-demo.git
cd crewai-demo
```

If you already cloned without submodules:

```sh
git submodule update --init --recursive
```

The submodules contain optional external skill catalogs. They are not required to run the Todo API or its tests.

## Application

`simple-todo-api` is a Python 3.12 FastAPI service backed by an in-memory, thread-safe store.

### Requirements

- Python 3.12
- [uv](https://docs.astral.sh/uv/)
- Docker, optional

Install the locked dependencies:

```sh
uv sync --python 3.12 --locked
```

Start one API process:

```sh
uv run --locked uvicorn app.main:app \
  --host 127.0.0.1 \
  --port 8000 \
  --workers 1 \
  --no-access-log
```

Open [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs) for interactive OpenAPI documentation.

## CrewAI

CrewAI is installed in the project environment and as a `uv` CLI tool:

```sh
uv sync --python 3.12 --locked
uv run --locked crewai --version
uv run --locked python -m crewai_app.config
```

For a machine-wide CLI, optionally run:

```sh
uv tool install "crewai>=1.15,<2"
```

The last command is a credential-safe configuration check. It reports only
whether a model and provider credential variable are configured; it never
prints secret values or makes an LLM request.

### CrewAI SDLC flow alternative

The repository also includes a CrewAI Flow that mirrors the SDLC orchestrator's
stage, approval, checkpoint, review, and Kanban state decisions:

```sh
uv run --locked python -m crewai_app.sdlc.cli \
  --feature "Add priority to Todo" \
  --stage discover
```

Without `--run-agent`, this prepares the requested stage and checkpoint without
making an LLM request. Configure `MODEL` and its matching provider key, then add
`--run-agent` to invoke the stage's focused specialist agent.

Resume from an existing campaign checkpoint:

```sh
uv run --locked python -m crewai_app.sdlc.cli \
  --feature "Add priority to Todo" \
  --checkpoint .checkpoints/crewai-sdlc/add-priority-to-todo.json \
  --stage specify
```

The Flow deliberately has no file-write, GitHub, shell, cloud, or deployment
tools. It produces structured stage artifacts and suggested Kanban transitions;
the surrounding approved SDLC process must execute consequential operations.
This keeps CrewAI aligned with the orchestrator's gate model rather than
granting agents unrestricted implementation authority.

This repository is intentionally provider-neutral. To run a real crew:

1. Copy `.env.example` to `.env`.
2. Set `MODEL=provider/model-id`.
3. Set the credential for that provider.
4. Keep `.env` local; it is ignored by Git.

Supported examples include `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, and
`GOOGLE_API_KEY`/`GEMINI_API_KEY`. Provider-specific CrewAI extras may be
required if they are added later; for example, `crewai[openai]` or
`crewai[anthropic]`. The current setup installs the base framework only and
does not make a model request.

### API

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/health` | Process health |
| `POST` | `/todos` | Create a Todo |
| `GET` | `/todos` | List Todos |
| `GET` | `/todos/{id}` | Get a Todo |
| `PATCH` | `/todos/{id}` | Update title and/or completion state |
| `DELETE` | `/todos/{id}` | Delete a Todo |

Example:

```sh
curl -X POST http://127.0.0.1:8000/todos \
  -H 'Content-Type: application/json' \
  -d '{"title":"Write documentation","completed":false}'
```

The API:

- rejects unknown, blank, null, or invalid update fields
- uses strict booleans and string validation
- returns `404` for missing Todos
- includes an `X-Request-ID` response header
- emits JSON request and lifecycle logs without request bodies or URLs

This is a local POC. There is no authentication, no persistent storage, and no production deployment. Todos are lost when the process restarts; use one worker because the store is process-local.

## Verify

Run the same application checks used by CI:

```sh
uv run --locked ruff check app automation crewai_app tests
uv run --locked ruff format --check app automation crewai_app tests
uv run --locked pytest -q
```

The dependency audit and Docker build also run in [`.github/workflows/ci.yml`](.github/workflows/ci.yml).

### Browser tests

Install the Playwright-managed Chromium browser once:

```sh
uv run --locked playwright install chromium
```

On a fresh Linux machine, install browser system libraries with the supported
Playwright command:

```sh
uv run --locked playwright install --with-deps chromium
```

Run only browser tests:

```sh
uv run --locked pytest -q -m browser
```

Every browser test records video automatically under `test-results/` because
the pytest configuration uses `--video=on`. Screenshots are captured on
failure. Playwright artifacts (`test-results/` and `playwright-report/`) are
ignored.

### Playwright MCP

The Playwright MCP server lets an agent drive a real browser interactively,
rather than scripting selectors. It is configured at project scope in
[`.mcp.json`](.mcp.json), which Copilot CLI and VS Code both read, and at user
scope in `~/.copilot/mcp-config.json` so it is available in every repository.
VS Code uses `.vscode/mcp.json`; that file is local because `.vscode/` is
ignored.

The server defaults to the Chrome channel, which is not installed here, so the
configuration passes `--browser chromium` to select the Playwright-managed
build. Install that build once per machine:

```sh
npx @playwright/mcp@0.0.78 install-browser chrome-for-testing
```

The version is pinned because the server and the browser it downloads are
released together; bump them together with
`npx @playwright/mcp@<version> install-browser chrome-for-testing`.

Verify the configuration loads and resolves to the workspace:

```sh
copilot mcp list
copilot mcp get playwright
```

Snapshots, console logs, and session files land in `.playwright-mcp/`, which is
ignored. Use the MCP server for exploratory checks of a running app; keep
anything that must run in CI in `pytest -m browser`, which is deterministic and
records video.

### Todo API SDLC replay

`scripts/playwright_todo_sdlc.py` replays the Todo API lifecycle against an
isolated worktree and records the run as video. It verifies the recorded
discovery/specification/plan artifacts, then executes the real gates (Ruff,
pytest, browser tests, dependency audit, Docker build) and drives `/docs` with
Playwright, asserting every `/todos` operation is exposed and that stored todos
are unmodified.

```sh
git worktree add --detach "$HOME/todo-api-sdlc" origin/master
uv run --locked python scripts/playwright_todo_sdlc.py \
  --campaign-path "$HOME/todo-api-sdlc" \
  --run-visual --record-video-dir .e2e/sdlc-replay
```

Add `--execute-kanban --approval "Jeff approves the Playwright Todo API SDLC replay scope"`
to create one issue and drive its Project #2 card through
`Backlog -> Ready -> In progress -> In review -> Done`. That flag performs real
GitHub mutations; the exact approval string is required. The campaign worktree
must be detached and clean, and the script refuses to touch the active checkout.

Playwright cannot invent discovery, specification, or plan reasoning: those
stages are verified from committed artifacts, and the browser work is limited
to what a deterministic script can drive.

### Session transcript chat replay

`scripts/sdlc_chat_replay.py` shows what the SDLC skill *actually did* in a
recorded Copilot CLI session. It reads the session's `events.jsonl`, keeps the
real prompts, assistant messages, and tool calls with their results, and streams
them into a chat UI with Playwright. Nothing is re-executed and no model is
called, so the replay is the historical transcript, not a re-run.

```sh
uv run --locked python scripts/sdlc_chat_replay.py \
  --session ~/.copilot/session-state/<session-id> \
  --grep "rerun sdlc for a simple feature demo" --limit 61 \
  --stages .e2e/sdlc-chat/todo-priority-stages.json \
  --speed 0.4 \
  --out .e2e/sdlc-chat/todo-priority-run.html \
  --record-video-dir .e2e/sdlc-chat/raw \
  --screenshot .e2e/sdlc-chat/todo-priority-run.png
```

This produced `todo-priority-run.mp4` (69 s) for the Add Todo priority run: one
prompt, 30 tool cards with their real output, and 15 SDLC narration messages that
carry the run from Stage 0 Setup to Stage 10 Deploy, including the deferred
backlog and deployment dispositions and the open acceptance item. A replay of a
*dicated* run beats replaying a long working session, because the chat then
contains only SDLC work.

- `--since`/`--until` bound the replay by event timestamp, both inclusive, so one
  feature's stages can be isolated from everything else the session did. This is
  the supported way to scope a replay to a single run: the command above yields
  exactly the 358 Todo API stage items — 22 prompts, 40 assistant messages, and
  148 tool calls — and stops at the POC acceptance handoff.
- `--grep` starts the replay at the first matching item (the real prompt, a tool
  call, or a result); `--offset`/`--limit` bound the slice by item count. An item
  count is easy to under-size: a 90-item slice showed only discovery and
  specification of a 358-item run and made the run look incomplete, so prefer the
  timestamp window and keep `--limit` well above the expected item count.
- `--stages <json>` turns the run into a chat instead of an undifferentiated tool
  log: each entry renders as an assistant message with the stage as its heading,
  before the item it narrates, so the replay reads
  `Setup -> Discover -> Specify -> Plan -> Backlog -> Implement -> Test -> CI/CD
  -> Review -> Deploy`. An entry is
  `{"stage": "...", "detail": "...", "index": 5}` or
  `{"stage": "...", "detail": "...", "match": "notes-api-discovery\\.md"}`:
  `index` is a non-negative integer, or `"end"` to append the message after the
  last item, which is where end-of-run dispositions and open items belong; `match`
  is a case-insensitive regex resolved against the first chat item whose text,
  model, tool name, or tool title contains it. Anchors survive a re-run whose
  tool-call count changed, and `--stages match found nothing` fails loudly rather
  than rendering a stage the run never reached.
  `docs/sdlc/notes-api-replay-stages.json` is a worked anchor manifest for the
  Notes API campaign runbook.
- `--speed` scales the pacing, `--hold-ms` keeps the final frame in the video.
- `--out` writes a self-contained HTML file that replays itself when opened.
- Injected system memories (`source: "memory"`) are skipped, and secret-looking
  values are redacted before rendering.
- Transcript text is embedded as JSON with `</` escaped, so a replayed tool
  result that itself contains `</script>` cannot terminate the page script.

The script prints render counts plus the last item so a run can be verified
without watching the video. Use this replay to show the agent's own reasoning
and tool trail; use `playwright_todo_sdlc.py` when you need re-executed gates.

`docs/sdlc/notes-api-runbook.md` is a full campaign runbook written for capture:
it names the evidence each stage must produce, maps those stages to replay stage
names, and documents both the live stage replay
(`scripts/playwright_notes_runbook.py`) and the transcript chat replay commands
with `docs/sdlc/notes-api-replay-stages.json`.

### Notes API SDLC through the ADE terminal

The Add Notes API SDLC is driven live, not replayed. `scripts/notes_sdlc_agent.py`
runs the stages from the chat runbook with a real model (default
`claude-haiku-5-5` on OpenCode Go; `ollama` and `copilot` engines are also
available). Its gates are answered from a terminal.

`tests/test_notes_ade_copilot_e2e.py` runs the full SDLC through the GitHub
Copilot CLI inside Orca ADE. Playwright types into the ADE terminal, answers
the five gates (Specification, Plan, Backlog, Implementation review,
Deployment), and answers the final decision with `NOTES_FINAL_REPLY` (default
`Accept POC`). It asserts on the gate log, the runbook artifacts, and pytest.

Prerequisites: Orca ADE running, its web UI paired in the Playwright profile
`ADE_PROFILE` (default `/tmp/ade/profile`), and the Copilot CLI on `PATH`.

```sh
NOTES_LIVE=1 uv run --locked pytest -q -s tests/test_notes_ade_copilot_e2e.py
```

The run takes roughly 10 to 20 minutes and records video and a trace. A
recording of a completed run (1 frame per second):

![Copilot CLI running the Notes API SDLC in Orca ADE](docs/ade-copilot-run.gif)

The other live tests (`tests/test_notes_ade_live_e2e.py`,
`tests/test_notes_chat_live_e2e.py`) are gated by the same `NOTES_LIVE=1`.

The Notes API itself is produced by this run in a detached worktree. It is
not yet merged into `app/`, so the API table above lists only the committed
Todo routes.

### TesterArmy E2E

TesterArmy is installed as a project-local dev dependency and provides the
`testerarmy`/`ta` cloud CLI:

```sh
npm ci
npm run testerarmy -- --version
npm run testerarmy:status
```

No TesterArmy credentials are configured.

> **Cloud runs are deferred (decided 2026-11-29, revisit 2026-12-29).**
> Do not authenticate or queue cloud runs during this window. Local
> verification (`npm run e2e:test`, `npm run browser:test`) is the supported
> path and requires no credentials. `ta status --json` reporting
> `"authenticated": false` is expected, not a defect.

To run cloud-managed tests, first authenticate interactively:

```sh
npm run testerarmy -- auth
```

For CI, set `TESTERARMY_API_KEY` as a secret and keep the value out of the
repository. Cloud runs require a cloud-reachable URL; TesterArmy cannot
directly reach this project's local `127.0.0.1` server.

The TesterArmy MCP server is registered in `.mcp.json` for project-level
GitHub Copilot CLI and VS Code sessions. It signs in through OAuth on first
use. Playwright remains useful for offline browser verification, while
TesterArmy manages persistent cloud QA coverage.

### TesterArmy local E2E runner

The repository also includes the current open E2E runner compatible with the
TesterArmy local testing workflow. It runs with `@e2e-dev/web`, starts the
FastAPI app from `e2e.config.ts`, and requires no AI model for exact UI tests:

```sh
npm ci
npx @e2e-dev/web install chromium
npm run e2e:doctor
npm run e2e:list
npm run e2e:test
```

`tests/todo-docs.e2e.ts` verifies the local OpenAPI documentation. Agent-driven
steps may be added later only after explicitly selecting and authenticating an
LLM provider. Exact local tests use Playwright-backed fixtures and require no
TesterArmy cloud project.

Natural-language execution is configured through the already-signed-in
Copilot CLI ACP executor. Opt in explicitly:

```sh
npm run e2e:natural
```

The test opens the local `/docs` page and asks Copilot to verify it exposes
the Todo API and POST route without modifying data. It remains opt-in so
normal local and CI tests stay deterministic and require no agent login.

## Container

```sh
docker build -t local-todo-api .
docker run --rm \
  -p 127.0.0.1:8000:8000 \
  local-todo-api
```

## Repository Layout

| Path | Purpose |
|---|---|
| `app/` | FastAPI app, models, and in-memory store |
| `tests/` | API, store, Kanban automation, runbook, and live Notes SDLC tests |
| `scripts/` | Notes SDLC runner, chat replay tools, and Playwright runbook drivers |
| `docs/sdlc/` | Add Notes API runbooks, replay stage manifests, and checkpoints |
| `automation/` | GitHub Project polling, dispatch, review, and policy code |
| `crewai_app/` | Credential-safe CrewAI installation/configuration checks |
| `.github/workflows/` | Application CI and SDLC Kanban automation |
| `.github/skills/` | Repository-owned Copilot skills and eval cases |
| `.github/external-skills/` | Vendored third-party skill examples |
| `docs/` | Discovery, plans, specifications, experience, and operating notes |
| `tools/` | Pinned external catalog submodules |

## GitHub Kanban Automation

[Project #2](https://github.com/users/jeff-gitcode/projects/2) uses:

```text
Backlog -> Ready -> In progress -> In review -> Done
```

The scheduled workflow in [`.github/workflows/sdlc-kanban.yml`](.github/workflows/sdlc-kanban.yml):

1. polls the explicitly selected project every five minutes
2. considers only open issues carrying `sdlc-automation`
3. requires a current maintainer approval bound to the issue plan revision
4. assigns Copilot for an eligible `Ready` item and moves it to `In progress`
5. waits for one linked, non-draft PR and verified CI before `In review`
6. runs a separate read-only Copilot CLI SDLC review for `In review`
7. moves to `Done` only when the full review returns `Go` without unresolved conditions

The workflow is controlled by `SDLC_AUTOMATION_ENABLED` and is currently enabled for this repository. Project and Copilot credentials are GitHub Actions secrets; they are never stored in the repository.

See [`docs/sdlc/kanban-automation.md`](docs/sdlc/kanban-automation.md) for enrollment, approval format, activation, recovery, and the verified/remaining live-test evidence.

Important boundaries:

- `Ready -> In progress` dispatch is live-tested.
- The live `In review` review/publication path still requires dedicated verification.
- Issue closure or GitHub's built-in Project behavior does not prove an SDLC review passed.
- `Done` does not mean deployed or accepted by the user.

## SDLC Skills

`jeff-sdlc-orchestrator-skill` coordinates staged delivery:

1. Discover
2. Specify
3. Plan
4. Backlog
5. Implement
6. Test
7. CI/CD
8. Review
9. Prepare deployment
10. Deploy, only with explicit approval

The orchestrator preserves checkpoints and stops at approval, credential, backlog, publishing, and deployment gates. Backlog and deployment may be skipped for a run, but not silently: the checkpoint must carry `Backlog decision:` and `Deployment decision:` with a reason and re-entry condition, and the stage report must repeat them under `Remaining Decisions`. `tests/test_sdlc_skill_contract.py` enforces that contract: valid eval cases with sequential IDs, both decision fields in the checkpoint template, and every run checkpoint under `docs/sdlc` carrying both fields with a re-entry condition whenever it defers. Start with natural language or use the documented stage prompts:

```text
/sdlc-discover <feature>
/sdlc-spec <feature>
/sdlc-plan <feature>
/sdlc-backlog <feature>
/sdlc-implement <feature>
/sdlc-test <feature>
/sdlc-cicd <feature>
/sdlc-review <feature>
/sdlc-prepare-deploy <feature>
/sdlc-deploy <feature>
```

### Repository Skills

| Skill | Responsibility |
|---|---|
| `jeff-explore-code-skill` | Repository discovery, regression analysis, specs, plans, and RFCs |
| `jeff-feature-implementation-skill` | Evidence-based implementation and focused verification |
| `jeff-project-generator-skill` | GitHub Project setup, fields, backlog items, and links |
| `jeff-sdd-ticket-skill` | Specification-driven issue and backlog breakdowns |
| `jeff-python-sdlc-delivery-skill` | Python testing, CI, Docker, health, and deployment preparation |
| `jeff-playwright-e2e-skill` | Choosing the right test layer, deterministic browser journeys, and verified recording evidence |
| `jeff-sdlc-orchestrator-skill` | Staged lifecycle coordination and checkpoints |
| `jeff-infrastructure-delivery-skill` | Docker, Terraform, ECS/EKS, guarded apply, and rollback |
| `jeff-security-review-skill` | Security review for code, APIs, dependencies, and infrastructure |
| `jeff-release-observability-skill` | Logs, metrics, tracing, health, alerts, and smoke evidence |
| `jeff-realmaster-skill` | RealMaster listing lookup through the connected browser |
| `jeff-web-search-skill` | Read-only website research through the connected browser |

External skill sources are kept separate under `.github/external-skills/`. Project-owned skills live under `.github/skills/jeff-*` and include local eval cases.

The package lock for installed skill sources is tracked in `skills-lock.json`. Machine-local `.agents/` installs are intentionally ignored.

## Documentation

- [`docs/todo-api-sdlc-flow.md`](docs/todo-api-sdlc-flow.md) — Todo API lifecycle
- [`docs/sdlc/kanban-automation.md`](docs/sdlc/kanban-automation.md) — Kanban automation operations
- [`docs/experience.md`](docs/experience.md) — SDLC and GitHub Projects lessons
- [`docs/kanban-board.md`](docs/kanban-board.md) — Kanban API architecture notes
- [`docs/code-sdlc.md`](docs/code-sdlc.md) — broader delivery-platform vision
- [`docs/crewai-sdlc-flow.md`](docs/crewai-sdlc-flow.md) — CrewAI Flow SDLC alternative
- [`CONTRIBUTING.md`](CONTRIBUTING.md) — setup and contribution workflow
- [`LICENSE`](LICENSE) — MIT license

## Working Agreements

- Generate and verify specifications before implementation.
- Keep local POC behavior distinct from production readiness.
- Verify consequential GitHub, CI, release, and infrastructure outcomes.
- Do not commit secrets or credentials.
- Preserve unrelated work outside the approved scope.
- Never claim deployment, acceptance, or review success without corresponding evidence.
