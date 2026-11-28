# CrewAI SDLC Architecture

## At a Glance

```mermaid
flowchart TD
    CLI["Developer or CLI"] --> Load["SdlcFlow.load_campaign"]
    Load --> Policy["Approval, revision, and prerequisite policy"]
    Policy -->|prepare only| Checkpoint["Campaign checkpoint"]
    Policy -->|"--run-agent"| Crew["build_stage_crew"]
    Crew --> Agent["One specialist Agent"]
    Agent --> Task["One structured Task"]
    Task --> Artifact["StageArtifact"]
    Artifact --> Evidence{"Independent evidence supplied?"}
    Evidence -->|No| Checkpoint
    Evidence -->|Yes| Complete["Completed stage and Kanban proposal"]
    Complete --> Checkpoint
```

The implementation separates three concerns:

1. **Flow control:** `SdlcFlow` owns stage order, gates, revisions, decisions,
   checkpoints, and Kanban proposals.
2. **Agent reasoning:** one specialist Agent and one Task generate a structured
   artifact for the selected stage.
3. **Trusted execution:** externally supplied evidence and authorized host
   processes perform repository reads, commands, GitHub actions, file writes,
   and deployment checks.

Crew output is never self-proving. A stage remains prepared or blocked unless
`CampaignState.evidence[stage]` contains independently verified evidence.

### Core constraints

- Runs one stage at a time; unsupported full mode is rejected.
- Uses no repository, shell, GitHub, cloud, or file-write tools by default.
- Does not perform an LLM request unless `--run-agent` is supplied and a matching
  provider/model configuration exists.
- Requires current and final revisions for Review.
- Requires revision-bearing review evidence before a Go or Done proposal.
- Emits no Kanban transition for blocked results.
- Stops smoke services and records cleanup in normal isolated-campaign use.
- Loads no provider credential into artifacts; credentials remain in ignored
  `.env` or the process environment.

## Scope

**Question:** How is CrewAI installed, configured, and wired as an alternative
SDLC orchestrator in this repository?

**Repository state:** The CrewAI implementation exists in the current working
tree and is not yet committed. The main application remains a FastAPI Todo API.

**Evidence availability:** Source files, tests, locked dependencies, official
CrewAI 1.15.45 API inspection, configuration smoke checks, and Git history were
available. CodeGraph/GitNexus was not used; targeted source search and direct
reads supplied the call graph.

## Findings

1. CrewAI is a project dependency and CLI, locked to `crewai>=1.15,<2`. The
   installed version during verification was `1.15.45`.
2. CrewAI is provider-neutral by default. `.env.example` lists supported model
   and credential variable names, while `.env` remains ignored.
3. `crewai_app/config.py` loads `.env` and reports whether a matching model and
   provider credential exist. It does not expose credential values or call an
   LLM.
4. `crewai_app/sdlc/flow.py` is the control plane. It validates campaign input,
   approval gates, stage evidence, review revisions, checkpoints, and suggested
   Kanban transitions.
5. `crewai_app/sdlc/crews.py` constructs one focused specialist Crew for the
   requested stage, with one Agent and one Task returning a structured
   `StageArtifact`.
6. Agents currently have no repository, shell, GitHub, cloud, file-write, or
   deployment tools. Crew output is a proposal until externally verified
   evidence is supplied.
7. The Flow has ten SDLC stages, but full multi-stage execution is deliberately
   rejected. The CLI currently runs one gated stage at a time.
8. Tests use a deterministic stub LLM, so Crew/Flow behavior is verifiable
   without provider credentials or network access.

## Entry Points

| Entry point | Role |
|---|---|
| `uv run --locked python -m crewai_app.config` | Credential-safe CrewAI readiness check |
| `uv run --locked python -m crewai_app.sdlc.cli` | One-stage SDLC Flow CLI |
| `crewai_app/sdlc/flow.py:SdlcFlow` | Programmatic Flow entry point |
| `crewai_app/sdlc/flow.py:load_campaign` | Flow `@start` handler |
| `crewai_app/sdlc/flow.py:run_stage` | Flow `@listen` stage executor |
| `crewai_app/sdlc/crews.py:build_stage_crew` | Agent/Task/Crew factory |
| `crewai_app/sdlc/policy.py:prerequisite_gate` | Approval and stage policy |

## Execution Flow

```mermaid
sequenceDiagram
    participant Caller as CLI or programmatic caller
    participant Flow as SdlcFlow
    participant Policy as prerequisite_gate
    participant Crew as Stage Crew
    participant State as CampaignState checkpoint
    Caller->>Flow: feature, stage, approvals, run-agent
    Flow->>State: load or create CampaignState
    Flow->>Policy: validate stage, approvals, and revisions
    alt blocked
        Policy-->>Flow: gate failure
        Flow->>State: save blocked result
    else prepare only
        Flow->>State: save prepared result
    else agent requested
        Flow->>Crew: kickoff with stage inputs
        Crew-->>Flow: StageArtifact
        Flow->>Flow: require independent evidence
        Flow->>Flow: bind review revision when applicable
        Flow->>State: save completed or blocked result
    end
```

## State and Data Flow

`CampaignState` records:

- feature and repository
- requested stage and execution mode
- deployment target
- ticket and Project item identity
- campaign path and revisions
- completion criteria and constraints
- approvals and completed stages
- independently verified stage evidence
- review decision and POC acceptance

The state flows into:

- `prerequisite_gate()` for stage blocking
- `crew_inputs()` for model prompts
- `build_stage_crew()` for stage-specific Agent and Task selection
- `kanban_sequence()` for transition proposals
- `save_checkpoint()` for local JSON persistence

Crew output is parsed as `StageArtifact`. The Flow does not trust the artifact
alone: it requires `CampaignState.evidence[stage]` before completion and, for
Review, requires both the current and reviewed revisions plus evidence naming
the reviewed revision.

## Crew and Agent Design

`crewai_app/sdlc/agents.py` defines ten stage agents:

- Repository Discovery Engineer
- SDLC Specification Architect
- Implementation Planner
- SDD Backlog Engineer
- Implementation Engineer
- Delivery Verification Engineer
- CI/CD Engineer
- Independent SDLC Reviewer
- Guarded Infrastructure Planner
- Guarded Release Operator

Each Agent uses:

- a focused role, goal, and backstory
- the configured or injected LLM
- `tools=[]`
- `allow_delegation=False`
- `max_iter=12`

This separation avoids overloading one “do everything” agent and makes the
stage contract explicit. The current design intentionally prefers one agent per
stage because each run has one objective and a distinct output schema.

## Policy and Approval Gates

`prerequisite_gate()` blocks:

- a stage whose immediately previous stage is incomplete, except `stage-only`
- Plan without specification approval
- Backlog without both implementation-plan and backlog approvals
- Implement without implementation-plan approval
- Review without both current and final revisions
- Review when current and final revisions differ
- Deploy without a Go review, deployment approval, and target environment

Unsupported full mode fails in `load_campaign()` rather than pretending that a
single stage is a full workflow.

## Kanban Semantics

The Flow returns transition proposals; it does not mutate GitHub:

- Backlog completion: `Backlog`
- Implementation preparation: `Ready`
- Confirmed implementation execution: may propose `In progress`
- Test/CI completion with evidence: `In review`
- Same-revision Review Go: `Done`
- Any blocked or unverified result: no transition

`Done` is not deployment or user acceptance.

## Credential Safety

- `.env.example` is tracked with empty variable names.
- `.env` is ignored.
- `get_status()` never prints credential values.
- Tests assert provider/model matching without storing real keys.
- Current supported provider mappings cover OpenAI, Anthropic, and
  Google/Gemini.

The base `crewai` package contains the OpenAI integration. Additional native
providers require their documented extras, such as `crewai[anthropic]` or
`crewai[google-genai]`, when selected.

## Testing

`tests/test_crewai_setup.py` verifies:

- missing credential/model state
- provider/model matching
- mismatched provider blocking
- secret values not entering status output

`tests/test_crewai_sdlc.py` verifies:

- prepare-only behavior without an LLM
- missing provider readiness
- prerequisite and approval blocking
- independent evidence requirements
- revision-bound review
- blocked-output handling
- Kanban proposal semantics
- checkpoint serialization
- unsupported full mode

`tests/stub_llm.py` provides a deterministic offline CrewAI `BaseLLM`, avoiding
network calls and provider keys.

Verification during implementation:

- 59 repository tests passed
- Ruff lint and format passed
- `pip-audit` reported no known vulnerabilities
- Docker build passed

## Current Limitations

- No agent currently reads repository files or executes commands.
- No agent writes code or test files.
- No direct GitHub issue, Project, PR, or CI integration is exposed.
- No deployment or infrastructure mutation tool is exposed.
- Stage completion requires evidence supplied by the surrounding trusted
  process; agents cannot self-assert completion.
- CrewAI emits deprecation warnings from its own internals under the current
  version, but tests filter `DeprecationWarning` from `crewai.*`.
- Full multi-stage CrewAI campaign execution is deliberately not implemented.

These limitations make the current implementation a safe **Flow control-plane
alternative**, not yet an operationally equivalent replacement for the Copilot
skill's repository and GitHub tool access.

## Path to Operational Equivalence

1. Add read-only repository discovery tools and require cited file paths.
2. Add bounded test/lint/audit tools that return immutable command evidence.
3. Add an implementation tool with explicit file scope, diff review, and
   approval-gated writes.
4. Add GitHub Project and issue tools with verified item IDs and transition
   source recording.
5. Add CI/PR revision tools for current-head evidence.
6. Add a separate security-review crew and preserve finding revisions through
   re-review.
7. Add deployment tools only behind an environment-specific approval boundary.
8. Implement gated multi-stage/full mode only after stage-only behavior is
   stable and fully evaluated.
9. Keep Flow-level policy authoritative; tools should not decide approval or
   transition semantics independently.

## Architecture Summary

The CrewAI setup separates **orchestration policy** from **agent reasoning**:

- Flow: stages, state, gates, revisions, checkpoints, Kanban proposals
- Crew: stage task orchestration
- Agent: one-stage artifact generation
- External trusted process: evidence collection and consequential actions
- Tests: deterministic, offline proof of Flow and policy behavior

That separation is the key design choice. It mirrors the repository's
orchestrator safety model without granting an LLM unrestricted filesystem,
GitHub, credential, or deployment authority.
