# CrewAI Demo

A personal software-delivery workspace that combines CrewAI, Copilot custom skills, repository discovery, specifications, implementation planning, testing, CI/CD, security review, infrastructure, observability, and GitHub Projects.

## Resources

- [GitHub repository](https://github.com/jeff-gitcode/crewai-demo)
- [GitHub Kanban project](https://github.com/users/jeff-gitcode/projects/2)
- [Documentation](docs/)
- [Journey GIF](docs/media/crewai-sdlc-journey.gif)
- [Journey video](docs/media/crewai-sdlc-journey.mp4)
- [Allure report screenshot](docs/media/allure-report.png)
- [Jeff project skills](.github/skills/)
- [External project skills](.github/external-skills/)

## Project Skills

| Skill | Responsibility |
|---|---|
| `jeff-explore-code-skill` | Explore repositories, reverse-engineer features, trace call chains, investigate regressions, generate specs, gap analyses, RFCs, migration plans, and implementation plans |
| `jeff-feature-implementation-skill` | Implement approved features with repository evidence, focused tests, verification, and review |
| `jeff-project-generator-skill` | Create and configure GitHub Projects, Kanban views, fields, backlog items, and repository links |
| `jeff-python-sdlc-delivery-skill` | Deliver Python APIs through implementation sequencing, pytest, Ruff, GitHub Actions, Docker, observability, guarded deployment preparation, and verification |
| `jeff-sdlc-orchestrator-skill` | Run a feature through numbered SDLC stages, resume from checkpoints, and stop at approval gates |
| `jeff-sdd-ticket-skill` | Create specification-driven GitHub tickets and epic/story/subtask backlog breakdowns |
| `jeff-infrastructure-delivery-skill` | Prepare and validate Terraform, Docker, AWS, ECS/EKS, LocalStack, rollback, and guarded infrastructure apply |
| `jeff-security-review-skill` | Perform evidence-based threat, vulnerability, secret, dependency, API, and infrastructure security reviews |
| `jeff-release-observability-skill` | Configure health, logs, metrics, tracing, dashboards, alerts, smoke verification, and release evidence |
| `jeff-realmaster-skill` | Search, inspect, compare, and summarize RealMaster listings in an authenticated Chrome session |
| `jeff-web-search-skill` | Perform read-only website searches through the connected Chrome session |

## Anthropic and External Skill Sources

The repository keeps Jeff-owned skills separate from external skills:

- Jeff-owned project skills: `.github/skills/jeff-*`
- Anthropic project skills: `.github/external-skills/anthropic/`

Selected Anthropic Agent Skills include:

- Document processing: `docx`, `pdf`, `pptx`, `xlsx`, `doc-coauthoring`
- Development: `frontend-design`, `mcp-builder`, `webapp-testing`, `claude-api`
- Visual and creative: `canvas-design`, `algorithmic-art`, `theme-factory`, `slack-gif-creator`, `web-artifacts-builder`
- Enterprise communication: `internal-comms`, `brand-guidelines`, `academy-guide`, `discernment-nudge`

External catalog sources are cloned under `tools/`:

- `tools/anthropic-skills`: official Anthropic Agent Skills and plugin metadata
- `tools/awesome-claude-skills`: curated standalone and Composio-oriented Claude skills
- `tools/awesome-agent-skills`: curated external Agent Skills reference catalog

Jeff skills are stored in `.github/skills/` for project use. External skills are stored in `.github/external-skills/` and can also be synchronized to `C:\Users\jeffl\.copilot\skills\` for user-level use.

## Step-by-Step SDLC Workflow

Use `jeff-sdlc-orchestrator-skill` to run one approved stage at a time:

| Stage | Skill | Result |
|---|---|---|
| Discover | `jeff-explore-code-skill` | Entry points, call chain, dependencies, affected files, evidence |
| Specify | `jeff-explore-code-skill` | Current/target specs, gap analysis, acceptance criteria |
| Plan | `jeff-explore-code-skill` | Implementation plan, task breakdown, migration, rollback |
| Backlog | `jeff-sdd-ticket-skill` + `jeff-project-generator-skill` | SDD issue and Kanban item |
| Implement | `jeff-feature-implementation-skill` | Test-first application changes |
| Test | `jeff-python-sdlc-delivery-skill` | Unit, integration, E2E, lint, format, dependency verification |
| CI/CD | `jeff-python-sdlc-delivery-skill` | GitHub Actions, Docker, health, and local verification |
| Security | `jeff-security-review-skill` | Threat, secret, dependency, API, IAM, container findings and decision |
| Review | Feature, security, and delivery skills | Go, Conditional Go, or No-Go review |
| Prepare deployment | `jeff-infrastructure-delivery-skill` | Terraform/Docker/AWS plan, secrets, migration, rollback, smoke tests |
| Release observability | `jeff-release-observability-skill` | Health, logs, metrics, tracing, dashboards, alerts, smoke evidence |
| Deploy | Infrastructure + observability skills | Explicitly approved apply, rollout, health, and rollback verification |

The orchestrator saves a checkpoint and stops at specification, plan, backlog, implementation, CI, security, and deployment gates.

## Stage Commands

Natural-language prompts are preferred, but the orchestrator also defines these stage shortcuts:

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

Stage commands do not bypass approval gates.

## Resume a Workflow

```text
Run the SDLC for "Add Todo priority".
Start at discovery.
Stop after each stage.
```

Resume from a completed checkpoint:

```text
Continue the Todo priority SDLC from the plan stage.
```

The orchestrator records the feature, completed stages, approved stages, artifacts, ticket, open decisions, unresolved failures, and next stage.

## Example Python Todo API Flow

The repository includes `docs/todo-api-sdlc-flow.md`, which describes a FastAPI/Pydantic Todo CRUD API and the following lifecycle:

```text
Product discovery
  -> Requirements and API contract
  -> Current/target-state spec
  -> Gap analysis
  -> Implementation plan
  -> Task breakdown
  -> Test-first implementation
  -> Unit/integration/E2E verification
  -> GitHub Actions CI
  -> Docker packaging
  -> Health and observability
  -> Guarded deployment
```

Example Copilot prompts:

```text
Use jeff-explore-code-skill to generate the current-state and target-state specs.
Use jeff-sdd-ticket-skill to create the Todo API implementation ticket.
Use jeff-python-sdlc-delivery-skill to implement the Todo API from docs/todo-api-sdlc-flow.md.
Add GitHub Actions CI and Docker packaging, but do not deploy or publish an image.
Run jeff-security-review-skill before release review.
Use jeff-infrastructure-delivery-skill to prepare ECS, but stop before apply.
Use jeff-release-observability-skill to define health checks, smoke tests, and rollback evidence.
Prepare ECS deployment for review, but stop before apply.
```

Cloud deployment and infrastructure mutation require explicit authorization. Infrastructure apply, credential creation, image publishing, registry mutation, AWS mutation, and deployment stop until Jeff approves them separately.

## Recorded journey video and Allure report

The recorded live CrewAI SDLC journey (5m 09s) shows the real Flow through both human
approval gates, validation and bounded repair, code review, completion, and the generated
Todo API's Swagger UI. The checked-in recording is narrated with burned-in explanatory
subtitles (36 cues) and voiceover; the GIF below is a 640×360, 2 fps preview of the full
journey:

![CrewAI SDLC journey](docs/media/crewai-sdlc-journey.gif)

- [Journey GIF preview](docs/media/crewai-sdlc-journey.gif)
- [Narrated video with burned-in subtitles and voice](docs/media/crewai-sdlc-journey.mp4)
- [Captioned video with soft `mov_text` subtitles](docs/media/crewai-sdlc-journey-captioned.mp4)
- [WebVTT subtitles](docs/media/crewai-sdlc-journey.vtt)

![Allure 3 report](docs/media/allure-report.png)

The Allure 3 report records the journey as one passed test with six steps and four
attachments (WebM video, WebVTT subtitles, captioned MP4, narrated MP4):

```bash
npm run test:e2e        # deterministic Swagger UI Todo journeys with video and step captions
npm run test:e2e:live   # real CrewAI SDLC journey (needs OPENAI_API_KEY; spends credits)
npm run report:allure   # builds the Allure 3 report in allure-report/
npm run verify:journey  # deterministic e2e + Allure report
npx allure open allure-report  # serve and view the Allure 3 report
```

The e2e reporter writes WebVTT from `test.step` timings into `allure-results/` alongside the
copied video, muxes a captioned MP4 with embedded `mov_text` subtitles, and builds a narrated
MP4 with burned-in subtitles plus synthesized voiceover (`scripts/narrate-video.mjs`, Windows
`System.Speech` voice `Microsoft Zira Desktop`; skipped gracefully elsewhere). View the report
with `npx allure open allure-report` (Allure 3). Upload `.e2e/results/`, `allure-results/`,
and `allure-report/` together in CI and gate the job on the e2e exit code. Videos mask
nothing; keep secrets out of the journey. `allure generate --clean` only cleans the output
directory, so delete `allure-results/` before a fresh recording if a previous run had tests
that no longer exist.

## Real CrewAI SDLC journey

The real-LLM E2E journey runs the actual CrewAI Flow with OpenCode Console Go
(`deepseek-v4.1-flash`), approves both gates, and drives the generated Todo API and
Swagger UI:

```powershell
$key = [Environment]::GetEnvironmentVariable('OPENCODE_API_KEY','User')
$env:OPENAI_API_KEY = $key
npm run test:e2e:live
```

`npm run test:e2e` excludes the `live_sdlc` tag so the default E2E run stays deterministic
and does not spend model credits.

The CLI LLM factory reads `OPENCODE_API_KEY` and uses the Go OpenAI-compatible endpoint,
defaulting to the non-reasoning `deepseek-v4.1-flash` model; the browser agent uses the
e2e `opencodeConsole` login from `e2e.config.ts`. The run spends real model credits and
takes several minutes. No key is written to any file or report: the test maps
`OPENAI_API_KEY` into the subprocess environment only. The journey passes the Todo API
contract as the objective and verifies the generated app through its HTTP API and
agent-driven Swagger UI. The video is a continuous recording of a read-only live dashboard
(`tests/sdlc-dashboard.ts`) that mirrors `workflow.json` and the artifacts during the CLI
workflow — stages, approval gates, validation, review — followed by the generated app's
Swagger UI. Its artifacts are `allure-results/<id>-video.webm`, `<id>-subtitles.vtt`,
`<id>-captioned.mp4` (embedded `mov_text` subtitles), `<id>-narrated.mp4` (burned-in
subtitles plus synthesized voiceover, built on Windows with the System.Speech voice
`Microsoft Zira Desktop`), and `<id>-result.json`, plus `allure-report/index.html`. The
latest recorded journey is copied to `docs/media/` for this README.

## Kanban

The project is connected to GitHub Project #2.

- Board view: **Kanban**
- Backlog: `Backlog`
- Ready: `Ready`
- Active: `In progress`
- Review: `In review`
- Complete: `Done`
- Planning fields: `Priority`, `Size`, `Estimate`, `Start date`, `Target date`

## Documentation

The `docs/` directory contains:

| Document | Purpose |
|---|---|
| `crewai-demo.txt` | One-day CrewAI and FastAPI learning plan |
| `crewai-delivery-agent.txt` | Multi-agent code-delivery design |
| `code-explore.txt` | Repository exploration and investigation workflow |
| `code delivery skill.txt` | Code-delivery skill architecture |
| `code-sdlc.md` | Full software-discovery and software-architect platform vision |
| `todo-api-sdlc-flow.md` | Reduced implementation lifecycle for a Python Todo API |
| `poc-operator-user-journey.md` | Operator-focused architecture, runbook, and verification journey |
| `media/` | Recorded journey GIF preview, narrated + captioned videos, WebVTT subtitles, and Allure report screenshot |
| `plans/` | E2E, video, captions, and testing design plans |
| `experience.md` | Lessons learned from skill generation and GitHub Projects setup |

## Repository Principles

- Prefer repository evidence over assumptions.
- Generate specifications before implementation plans.
- Use test-first slices for application behavior.
- Keep specification, implementation, tests, CI/CD, security, infrastructure, observability, and deployment as reviewable layers.
- Verify every consequential outcome with commands or platform evidence.
- Never commit secrets or credentials.
- Never report infrastructure or deployment success without apply, rollout, health, and smoke-test evidence.
- Preserve existing behavior outside the approved scope.
