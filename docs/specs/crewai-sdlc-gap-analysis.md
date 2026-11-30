# CrewAI SDLC Gap Analysis

Status: draft for human review. Derived from code reads on the feature branch; no code changed.

## Current state (evidence)

- `crewai_app/sdlc/flow.py`: `SdlcFlow` runs one requested stage per run. It checks prerequisites, writes checkpoints, and returns `prepared`, `blocked`, or the agent artifact. `execution_mode == "full"` raises `Full mode is not implemented`.
- `crewai_app/sdlc/agents.py`: 10 agents, one per stage (`discover`, `specify`, `plan`, `backlog`, `implement`, `test`, `cicd`, `review`, `prepare_deployment`, `deploy`). Every agent is built with `tools=[]`.
- `crewai_app/sdlc/crews.py`: one agent, one task, sequential crew per stage. `Stage.IMPLEMENT` says "Do not claim file writes without external execution evidence", so the implement stage produces text only.
- `crewai_app/sdlc/policy.py`: gates (`prerequisite_gate`), next-stage mapping, and Kanban sequencing as data. No GitHub calls.
- `crewai_app/sdlc/models.py`: `CampaignState` and `Stage` enum. No Product Owner or UAT stage.
- Tests: `tests/test_crewai_sdlc.py`, `tests/test_crewai_setup.py`, `tests/test_sdlc_skill_contract.py`.

## Target state (from docs/crewai-sdlc-plan.md)

Nine roles: Product Owner, Business Analyst, Architect, Planner, Developer, Code Reviewer, QA Engineer, UAT Validator, Release Manager. Developer, Architect, and Planner need tools (CodeGraph, GitHub, filesystem). The later "Mature AI-Driven SDLC" section describes a multi-stage pipeline with a knowledge graph.

## Gaps

| # | Gap | Evidence | Severity |
|---|-----|----------|----------|
| G1 | Agents have no tools; Architect, Developer, and Planner cannot read the repo or open PRs | `agents.py` `tools=[]` | High |
| G2 | Role set differs: no Product Owner, Code Reviewer separate from review, UAT, or Release Manager | `models.py` `Stage`, `agents.py` | Medium |
| G3 | Full-workflow mode is missing | `flow.py` `load_campaign` raises | High |
| G4 | Implement stage cannot write files; no branch or PR creation | `crews.py` `STAGE_TASKS[IMPLEMENT]` | High |
| G5 | Kanban sync is policy data only, not live GitHub mutation | `policy.py` `kanban_sequence` | Medium |
| G6 | Knowledge graph (CodeGraph) and OpenSpec integrations are absent | plan sections 4 and 6 | Low for MVP |
| G7 | No end-to-end test that runs the flow with a stub LLM through several stages | test files cover single stages | Medium |

## Risks

- Giving tools to LLM agents without approval gates could mutate GitHub or the filesystem. Keep write tools behind the existing gates and `--approval` checks.
- Reusing the same `Stage` enum for role mapping could couple roles to the current 10 stages. Decide on the mapping before adding roles.

## Open decisions

1. Keep the 10 current stages and add roles as mapping, or move to the 9 roles from the plan?
2. Which tools are in scope for the first slice: read-only repo tools only, or also GitHub write tools behind approval?
3. Does "full" mode mean stopping at each approval gate (as the orchestrator skill describes), or running unattended?
