# Jeff SDLC Orchestrator Architecture

## At a Glance

```mermaid
flowchart TD
    U["User intent or stage command"] --> O["jeff-sdlc-orchestrator-skill"]
    O --> C["Classify intent and verify scope, approvals, checkpoint, revisions, and Project item"]
    C --> D["Discovery / Spec / Plan"]
    D --> E["jeff-explore-code-skill"]
    C --> B["Ticket / Backlog"]
    B --> SDD["jeff-sdd-ticket-skill"]
    SDD --> PG["jeff-project-generator-skill"]
    C --> I["Implementation"]
    I --> FI["jeff-feature-implementation-skill"]
    C --> T["Test / CI / Container"]
    T --> PY["jeff-python-sdlc-delivery-skill"]
    C --> SEC["Security / Go-No-Go"]
    SEC --> SR["jeff-security-review-skill"]
    C --> REL["Prepare / Deploy / Rollback"]
    REL --> INF["jeff-infrastructure-delivery-skill"]
    REL --> OBS["jeff-release-observability-skill"]
```

The orchestrator owns **policy and sequencing**. The sub-skills own
**specialist procedures**. Repository tools, `gh`, tests, CI, platform APIs,
human approvals, and verification evidence supply execution.

### Core invariants

1. Read-only intent remains read-only; a question or card move is not execution
   authority.
2. A plan approval is not backlog, credential, deployment, or publication
   approval.
3. Checkpoints are evidence, not authority. Resume re-verifies current
   repository, PR, CI, Project, and approval state.
4. Every Kanban transition is verified after mutation.
5. `Done` requires a same-revision Go review; issue closure or CI alone is not
   proof.
6. Review findings remain open until the final revision is re-reviewed.
7. CrewAI or Copilot pollers are alternative execution mechanisms; the
   orchestrator policy must prevent duplicate dispatch and preserve explicit
   human gates.
8. POC acceptance is a separate explicit gate after tests, CI, review, and
   Kanban completion.

## Scope

**Question:** How is `.github/skills/jeff-sdlc-orchestrator-skill` set up, how
does it coordinate its sub-skills, and how does work move from request to
evidence and completion?

**Repository state:** The orchestrator and all coordinated Jeff skills are
stored as repository skills under `.github/skills/`. The repository also
contains a separate implemented GitHub Kanban poller and a CrewAI alternative.

**Evidence:** This report is based on the orchestrator, coordinated skill
definitions, eval sets, automation sources, existing SDLC artifacts, tests, and
Git history. No CodeGraph/GitNexus tool was available; targeted reads and
repository searches supplied the call graph.

## Entry Point

The primary entry point is
`.github/skills/jeff-sdlc-orchestrator-skill/SKILL.md`.

Its trigger description covers:

- running or resuming an SDLC
- selecting or explaining a lifecycle stage
- approval and checkpoint recovery
- SDD/backlog progression
- GitHub Project/Kanban synchronization

The skill does not run every stage automatically. It first classifies intent:

```mermaid
flowchart LR
    I[Intent] --> E[execute]
    I --> R[resume]
    I --> Q[inspect]
    I --> A[approve]
    I --> X[explain]
```

`inspect` and `explain` are read-only. `approve` authorizes only the gate and
scope just presented. A broad phrase such as “do it” does not authorize later
deployment, credential, GitHub, or publication gates.

## Coordinated Skills

| Sub-skill | Primary responsibility |
|---|---|
| `jeff-explore-code-skill` | Discovery, current-state/target-state analysis, gap analysis, RFCs, implementation plans |
| `jeff-sdd-ticket-skill` | Specification-driven issue, acceptance criteria, tasks, risks, evidence links |
| `jeff-project-generator-skill` | GitHub Project setup, fields, board views, issue/item linkage, verified status updates |
| `jeff-feature-implementation-skill` | Test-first code implementation, focused verification, review package |
| `jeff-python-sdlc-delivery-skill` | Python/FastAPI tests, Ruff, dependency audit, CI, Docker, health and guarded deployment |
| `jeff-security-review-skill` | Read-only threat/security review and Go/Conditional Go/No-Go decision |
| `jeff-infrastructure-delivery-skill` | Docker, Terraform, AWS ECS/EKS, LocalStack, plan/apply separation, rollback |
| `jeff-release-observability-skill` | Health, logs, metrics, tracing, alerts, smoke checks, release and rollback evidence |

These are instructions, not a single executable program. The active coding
agent reads the relevant skill and uses repository/GitHub tools as authorized.

## Stage-to-Skill Map

| Stage | Main skill | Output or action |
|---|---|---|
| 1. Discover | `jeff-explore-code-skill` | Entry points, call chain, dependencies, affected files, risks, unknowns |
| 2. Specify | `jeff-explore-code-skill` | Current-state spec, target-state spec, gap analysis |
| 3. Plan | `jeff-explore-code-skill` | Ordered implementation plan, files, tests, rollback, evidence |
| 4. Backlog | `jeff-sdd-ticket-skill` + `jeff-project-generator-skill` | One authorized SDD issue and Project item at Backlog |
| 5. Implement | `jeff-feature-implementation-skill` | Approved, test-first repository changes |
| 6. Test | `jeff-python-sdlc-delivery-skill` + optional `jeff-security-review-skill` | Unit/API/E2E, lint, format, audit, review prerequisites |
| 7. CI/CD | `jeff-python-sdlc-delivery-skill` | GitHub Actions, container build, local/hosted evidence |
| 8. Review | implementation + security + delivery skills | Go, Conditional Go, or No-Go |
| 9. Prepare deployment | `jeff-infrastructure-delivery-skill` + `jeff-release-observability-skill` | Non-applied environment, IAM, migration, rollback, smoke plan |
| 10. Deploy | same deployment skills, only after explicit approval | Apply, rollout, health, smoke and rollback verification |

## Execution Modes

### Step-by-step

Runs one stage, records its artifact or evidence, and stops. This is the
default and safest mode.

### Stage-only

Runs exactly the requested stage. It does not proceed to later work or infer
missing approvals.

### Full workflow

Runs non-consequential stages in sequence, but still stops at:

- specification approval
- implementation-plan approval
- backlog-creation approval
- deployment approval
- image publishing
- secret/credential creation

### Isolated campaign

Used for destructive replacement tests or examples that must not alter the
active checkout. It records:

- base revision
- explicit disposable worktree path
- active-checkout dirty state
- no-push/no-deploy boundaries
- process cleanup and artifact handoff

## Lifecycle and Gate Flow

```mermaid
flowchart LR
    R[Request] --> C[Classify intent]
    C --> S[Inspect repository, checkpoint, and GitHub state]
    S --> T[Choose stage]
    T --> A[Enforce prerequisite approval]
    A --> D[Delegate to stage skill]
    D --> V[Verify output and evidence]
    V --> CP[Update checkpoint]
    CP --> K[Verify selected Kanban transition]
    K --> G[Stop at next human or consequential gate]
```

The key invariant is that evidence belongs to a specific revision and selected
resource. A checkpoint is historical evidence, not authority over current state.
Before resuming or moving a card, the orchestrator re-reads the repository,
approval, PR head, CI evidence, review decision, and board state.

## Artifacts

The expected local artifact set is:

```text
docs/discovery/<feature>-discovery.md
docs/specs/<feature>-current-state.md
docs/specs/<feature>-target-state.md
docs/specs/<feature>-gap-analysis.md
docs/plans/<feature>-implementation-plan.md
docs/sdlc/<feature>-checkpoint.md
docs/reviews/<feature>-review.md
```

Not every feature needs every file. The orchestrator selects artifacts based on
requested stages and repository conventions.

The checkpoint binds:

- feature and repository
- execution mode and campaign isolation
- base/current/final revisions
- completed and approved stages
- backlog authorization and item identity
- PR identity, base/head, and draft state
- CI workflow/run/check and conclusion
- review revision and decision
- verified Kanban status and transition source
- unresolved failures, next stage, stop reason, and user acceptance

## Sub-Skill Boundaries

### Discovery versus implementation

`jeff-explore-code-skill` must establish repository evidence before
`jeff-feature-implementation-skill` creates a plan or code. The exploration
skill is also responsible for current/target specs, gaps, plans, migrations,
RFCs, and root-cause evidence.

### Ticket versus Project

`jeff-sdd-ticket-skill` authors the specification-driven content. It does not
automatically gain permission to mutate GitHub. If issue creation is authorized,
it creates that issue; if Project linkage is separately authorized,
`jeff-project-generator-skill` adds it to the confirmed Project.

Plan approval does not itself authorize public backlog creation.

### Implementation versus delivery

`jeff-feature-implementation-skill` owns application changes and focused tests.
`jeff-python-sdlc-delivery-skill` owns broader Python delivery verification:
full tests, lint, audit, CI, Docker, observability, and guarded deployment.

### Review versus acceptance

`jeff-security-review-skill` is read-only unless a fix is separately requested.
Its findings remain open until the final revision is re-reviewed.

A Go review may allow a Kanban card to move to Done, but it does not establish:

- deployment
- production readiness
- user POC acceptance
- permission to publish or mutate infrastructure

## GitHub Kanban Behavior

For an explicitly selected item, the orchestrator uses:

```mermaid
stateDiagram-v2
    [*] --> Backlog
    Backlog --> Ready
    Ready --> InProgress
    InProgress --> InReview
    InReview --> Done: same-revision Go
    InReview --> InReview: Conditional Go or new evidence
    Done --> [*]
```

Rules:

- Backlog: approved item created or selected
- Ready: backlog/plan gate approved, before implementation starts
- In progress: implementation actually starts
- In review: required current-head tests/checks pass
- Done: same-revision Go review with no unresolved conditions

Before mutation, the orchestrator verifies:

- owner and Project number
- item identity
- Status field and target option IDs
- current and expected status
- plan revision
- PR base/head and current CI evidence where applicable
- review revision before Done

After every mutation, it re-reads and verifies the item.

The repository also has a separate GitHub-hosted poller in
`automation/kanban_sync.py` and `.github/workflows/sdlc-kanban.yml`. That poller
can react to an enrolled issue moved to Ready, but skill-driven implementation
must avoid double execution by choosing one execution owner.

## GitHub Poller Separation

The poller is an execution implementation, not a replacement for skill policy:

```mermaid
sequenceDiagram
    participant W as Workflow
    participant P as Project #2
    participant G as GitHub Issue and PR
    participant C as Copilot
    W->>P: Read items and status
    P-->>W: Enrolled open issue
    W->>G: Verify maintainer approval and plan revision
    W->>C: Assign approved implementation
    C-->>G: Open or update linked PR
    W->>G: Verify PR and CI evidence
    W->>W: Run isolated SDLC review
    W->>P: Publish result and move card on Go
```

Its credentials and mutations are still external consequences. The orchestrator
must inspect its enablement, recent run, labels, assignment, PR, and board state
rather than assuming a local skill invocation means hosted automation ran.

## Dependency Graph

```mermaid
flowchart TD
    O["jeff-sdlc-orchestrator-skill"] --> EX["jeff-explore-code-skill"]
    O --> SDD["jeff-sdd-ticket-skill"]
    SDD --> PG["jeff-project-generator-skill"]
    O --> FI["jeff-feature-implementation-skill"]
    O --> PY["jeff-python-sdlc-delivery-skill"]
    PY --> PG
    O --> SR["jeff-security-review-skill"]
    O --> INF["jeff-infrastructure-delivery-skill"]
    O --> OBS["jeff-release-observability-skill"]
    EX --> SPEC["Search, history, specs, and plans"]
    FI --> TESTS["Repository changes and focused review"]
    PY --> VERIFY["pytest, Ruff, audit, CI, and Docker"]
```

## Verification Model

Skill definition verification:

- each skill retains YAML `name` and `description`
- each has eval cases under `evals/evals.json`
- `quick_validate.py` validates skill structure where used

Behavior verification:

- targeted and full pytest/Ruff/audit commands
- GitHub Actions evidence
- Docker build/smoke checks
- Project item re-reads after transitions
- security review and re-review of fixed revisions
- explicit final POC acceptance

The orchestrator never treats these as interchangeable. Local tests do not
prove hosted CI; hosted CI does not prove POC acceptance; Done does not prove
deployment.

## Failure and Recovery

On a blocked or failed stage:

1. preserve completed artifacts and work
2. record the exact failure and pending transition
3. do not repeat completed work automatically
4. stop when current state contradicts the checkpoint
5. reconcile approval, issue, PR, CI, review, and board revisions
6. resume only from verified current state

For an ambiguous GitHub action or agent dispatch, manual reconciliation is
preferred over duplicate assignment or duplicate review.

## Current Limitations

- Skill behavior depends on the host agent correctly invoking and respecting
  the instructions; the skills are policy documents, not runtime-enforced code.
- `full` workflow mode still requires human gate handling between runs.
- Each sub-skill may use its own tooling conventions.
- GitHub Project access requires appropriate authentication scopes.
- Tool-less reasoning and fabricated evidence are prevented by the repository
  workflow expectations, but the host agent must actually run the claimed
  verification commands.
- The standalone CrewAI Flow currently implements a guarded alternative
  control plane but does not yet expose the full operational tool surface.

## Architecture Summary

The Jeff SDLC orchestrator is a **policy and coordination layer**:

- it classifies intent
- selects the stage
- invokes specialist skills
- enforces human and consequence gates
- binds evidence to revisions and resources
- synchronizes an explicitly selected Kanban item
- checkpoints progress
- separates review, deployment, and user acceptance

The sub-skills provide specialist procedures. Repository tools, `gh`, tests,
CI, and human approvals provide execution and evidence. This separation is the
main design advantage: no single skill silently owns discovery, implementation,
GitHub mutation, release approval, and deployment.
