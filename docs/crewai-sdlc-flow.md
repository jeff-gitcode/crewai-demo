# CrewAI SDLC Flow

This repository includes a CrewAI alternative to
`.github/skills/jeff-sdlc-orchestrator-skill`. The CrewAI layer uses a Flow for
stage and gate control and one focused agent for the selected stage.

## Mapping

| SDLC stage | CrewAI responsibility |
|---|---|
| Discover | Repository evidence plan |
| Specify | Current/target/gap specifications |
| Plan | Ordered implementation and evidence plan |
| Backlog | Scoped SDD ticket proposal after explicit authorization |
| Implement | Approved test-first implementation proposal |
| Test/CI | Verification plan and interpretation of supplied evidence |
| Review | Independent structured Go/Conditional Go/No-Go artifact |
| Prepare deployment | Deployment, migration, rollback, and stop plan |
| Deploy | Explicitly approved release plan; never applied by default |

## Control plane

`crewai_app/sdlc/flow.py` owns:

- stage ordering
- specification, plan, backlog, and deployment approvals
- revision-bound review
- revision-containing verification evidence
- checkpoint serialization
- Kanban transition proposals
- blocked/failed outcomes
- explicit POC completion and review semantics

Crew output is treated as an artifact proposal. A stage is not complete, and a
Kanban transition is not safe, until independently verified evidence is present
in `CampaignState.evidence`.

## Agents and tools

Each stage gets one focused Agent with a narrow role, goal, and backstory. The
agents currently have no file-write, shell, GitHub, cloud, or deployment tools.
This is intentional: the Flow can safely generate stage artifacts without
granting model-initiated consequential actions.

To add repository or MCP tools later, give each stage only the capabilities it
needs and retain Flow-level approval gates. Never give implementation, GitHub,
deployment, or secret tools directly to an unconstrained agent.

## Run

Prepare a stage without calling an LLM:

```sh
uv run --locked python -m crewai_app.sdlc.cli \
  --feature "Add Todo priority" \
  --stage discover
```

Configure `MODEL` and the matching provider variable in `.env`, then run:

```sh
uv run --locked python -m crewai_app.sdlc.cli \
  --feature "Add Todo priority" \
  --stage discover \
  --run-agent
```

Resume from a checkpoint while explicitly changing the selected stage or
adding an approval:

```sh
uv run --locked python -m crewai_app.sdlc.cli \
  --feature "Add Todo priority" \
  --checkpoint .checkpoints/crewai-sdlc/add-todo-priority.json \
  --stage specify \
  --approval specification
```

`--execution-mode full` is rejected by design until multi-stage execution with
the same approval boundaries is implemented.

## Testing

Crew and Flow tests use a deterministic stub LLM. They execute no network
requests and require no provider key:

```sh
uv run --locked pytest -q tests/test_crewai_sdlc.py tests/test_crewai_setup.py
```
