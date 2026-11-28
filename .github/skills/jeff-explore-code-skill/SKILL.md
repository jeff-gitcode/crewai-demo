---
name: jeff-explore-code-skill
description: Use when Jeff asks to explore or reverse-engineer a repository, explain a feature, trace code paths, investigate dependencies or regressions, find a probable root cause, reverse-engineer a specification, analyze an implementation gap, generate or update an architecture Markdown document, generate an RFC or migration plan, or prepare an evidence-grounded fix or implementation plan. Combine CodeGraph structural analysis with Git history, blame, commits, pull requests, and ownership evidence, and use Mermaid diagrams for flows, architecture, state, and sequence views.
---

# Jeff Code Exploration Skill

Investigate the repository as a senior engineer. Use available code intelligence before broad file scans, combine static structure with repository evolution, and continue until the requested behavior is explained or the evidence stops short. If CodeGraph is unavailable, use available symbol search or targeted file searches and direct reads to trace relationships; do not claim a CodeGraph-derived call graph.

For discovery, planning, specification, migration, or RFC requests, ground every conclusion in the repository:

```mermaid
flowchart LR
    Q[Question] --> D[CodeGraph or targeted source search]
    D --> K[Knowledge: entry points, calls, dependencies, data flow]
    K --> G[Git and GitHub history]
    G --> S[Specification]
    S --> R[Human review]
    R --> P[Implementation plan and tasks]
```

Do not generate implementation plans from assumptions. Reverse-engineer and specify current behavior before proposing target behavior or implementation tasks.

## Investigation modes

### Feature exploration

Use for questions such as “how does login work?”, “where is X implemented?”, or “what happens when Y is called?”

1. Search for feature keywords with `codegraph-codegraph_explore` when available; otherwise use targeted source searches.
2. Identify entry points, major functions/classes, and boundary services.
3. Trace callers, callees, dependencies, and data flow.
4. Compare only the relevant source files and existing tests.
5. Separate direct evidence from inferred relationships.

Return:

- Entry point
- Execution flow
- Key symbols and files
- Dependencies
- Data flow
- Important tests or configuration
- A concise architecture summary

### Root cause analysis

Use for bugs, errors, incidents, regressions, or unexpected behavior.

1. **Locate the failure point**
   - Use the error, stack trace, log, endpoint, or user-described symptom.
   - Search the relevant symbols and call paths with CodeGraph or targeted source searches.

2. **Trace the call chain**
   - Identify the caller, callee, repository/service boundary, dependency, and data transformation.
   - Inspect the smallest set of source files needed to establish the chain.

3. **Inspect repository evolution**
   - Use native Git and GitHub CLI for blame, history, recent commits, and related pull requests when available.
   - For a suspicious file or line, compare the change that altered the behavior and identify ownership or author context.
   - Do not infer causation from recency alone.

4. **Generate evidence-ranked hypotheses**
   - Rank candidates HIGH, MEDIUM, or LOW.
   - Each candidate must cite source behavior, call-chain evidence, and repository-history evidence when history is relevant.
   - State missing evidence and uncertainty.

Return:

- Investigation summary
- Findings
- Suspected root cause
- Evidence
- Alternative hypotheses
- Recommended fix
- Confidence

Do not describe a guess as a root cause. Use “candidate,” “probable,” or “confirmed” according to the evidence.

### Regression investigation

1. Identify the known-good and known-bad behavior or versions.
2. Trace the working and broken paths.
3. Compare relevant source and test changes.
4. Identify the commit or pull request that introduced the behavioral difference.
5. Explain the difference and the likely fix.

Return:

- Working path
- Broken path
- Regression commit
- Regression pull request, if found
- Affected files
- Behavioral difference
- Suggested fix

## Specification and architecture modes

### Current-state spec

Use for `/spec-current <feature>` or requests to document exactly what exists today.

1. Use CodeGraph or targeted source searches to find feature symbols, entry points, dependencies, external services, and data flow.
2. Use Git history to identify major refactors, ownership, origin pull requests, and recent relevant changes.
3. Produce `current-state-spec.md` or a named equivalent.
4. Document architecture, business flow, components, functional behavior, non-functional constraints, technical debt, risks, and unknowns.

### Target-state spec

Use for `/spec-target <feature>` or requests to describe a desired architecture or behavior.

1. Complete or summarize current-state discovery.
2. Separate explicit desired changes from inferred improvements.
3. Define business flow, components, functional requirements, non-functional requirements, dependencies, security, observability, reliability, migration, and risks.
4. Ask for clarification when a target requirement has multiple reasonable interpretations.

### Gap analysis

Use for `/gap <feature>` or requests comparing current and future behavior.

Produce `gap-analysis.md` with:

- Current state
- Future state
- Missing capabilities
- Gaps
- Risks
- Migration steps
- Open decisions
- Required evidence

### Implementation plan

Use for `/plan <feature>` or requests such as “create an implementation plan,” “add PayPal support,” or “prepare a task breakdown.”

1. Reverse-engineer the affected current code and its dependencies.
2. Generate or update a current-state spec and target-state spec if the repository does not already have both.
3. Create a human-reviewable specification before the plan.
4. Map affected files and components.
5. Decompose work into ordered phases with prerequisites, files, tests, migrations, rollout, rollback, observability, and acceptance criteria.
6. Surface assumptions and unresolved decisions rather than hiding them.

Produce `implementation-plan.md` or the repository's established plan format.

## Markdown artifact generation

When Jeff asks to generate, append to, or update a Markdown file:

1. Treat the file request as part of the investigation outcome, not as a
   separate summary detached from the evidence.
2. Prefer the requested path. If no path is supplied, use the repository's
   established `docs/` location and name the artifact for its purpose.
3. Append new evidence at the location Jeff requests, including “at the top.”
   Preserve useful existing content and avoid replacing unrelated sections.
4. Include the evidence, assumptions, unknowns, and affected components that the
   artifact needs. Do not paste secrets, tokens, private URLs, or unrelated
   session data.
5. After writing, re-read the result and validate local file/code references.
   For a documentation-only task, report the created or updated path; code tests
   are not required unless the repository has documentation checks.

## Diagrams

Use a fenced `mermaid` block whenever the investigation needs a visual diagram
for:

- architecture or component relationships
- call flow or data flow
- request or process sequence
- lifecycle or state transitions
- deployment topology
- migration phases

Prefer the diagram type that matches the evidence:

```text
flowchart: component or data-flow relationships
sequenceDiagram: time-ordered interactions
stateDiagram-v2: lifecycle or status transitions
graph: simple dependency relationships
```

Do not use box-drawing characters or ASCII arrows to simulate a diagram in
Markdown. Mermaid is the default; use tables or prose when a diagram would add
no useful information. Keep node names evidence-based and label uncertainty
explicitly.

### Migration plan

Use for `/migration-plan <goal>`:

- Source and target states
- Dependency and data changes
- Ordered migration phases
- Backward compatibility
- Rollout and rollback
- Verification
- Cutover risks
- Stop conditions

### RFC

Use for `/rfc <feature>`:

- Context
- Current architecture
- Proposal
- Alternatives
- Security and reliability
- Operational impact
- Migration
- Rollout
- Open questions
- Decision required

### Root-cause fix plan

Use for `/rootcause <issue>`:

1. Locate the endpoint or failing function.
2. Build the call chain.
3. Find the failing dependency or state transition.
4. Check GitNexus/native Git for recent changes, refactors, PRs, and blame.
5. Generate a root-cause report.
6. Produce an evidence-grounded fix plan after identifying the root cause or candidate causes.

Recommended commands:

```text
/explore <feature>
/spec-current <feature>
/spec-target <feature>
/gap <feature>
/plan <feature>
/rootcause <issue>
/migration-plan <goal>
/rfc <feature>
```

## Required evidence

Before concluding an investigation:

- [ ] Located an entry point
- [ ] Built the relevant call chain
- [ ] Examined dependencies
- [ ] Checked relevant source and tests
- [ ] Checked git history or explicitly stated it was unavailable
- [ ] Checked blame or the introducing change where relevant
- [ ] Checked related pull requests or stated none were available
- [ ] Compared recent changes for regressions
- [ ] Verified ownership only when useful and available
- [ ] Distinguished evidence from inference
- [ ] Identified affected components for spec and plan requests
- [ ] Generated or reviewed a specification before implementation planning
- [ ] Marked target-state assumptions and open decisions

## Tool workflow

- Prefer `codegraph-codegraph_explore` for symbol relationships and repository structure.
- If CodeGraph is unavailable, use available code intelligence, then targeted file searches and reads; report the limitation when it affects confidence.
- Use targeted `rg`, `glob`, and file views to read only evidence files.
- Use `git --no-pager` commands for blame and history; use `gh` for pull-request or commit context.
- Do not scan or read the whole repository before identifying a likely entry point.
- If GitNexus is unavailable, use native Git/GitHub evidence and report the limitation.
- If repository history is unavailable, shallow, or non-authoritative, say so.

## Investigation report

Use this structure:

````markdown
# Investigation Summary

## Scope
- Question:
- Repository state:
- Evidence availability:

## Findings
1. ...

## Execution / Call Flow
```mermaid
flowchart LR
    A[Evidence-backed entry point] --> B[Next verified component]
```

## Suspected Root Cause
**Confidence:** HIGH | MEDIUM | LOW
...

## Evidence
- Source:
- Call graph:
- Git history:
- Tests:

## Recommended Fix
- ...

## Remaining Unknowns
- ...
````

For feature explanations, use the entry-point/execution/dependencies/data-flow format instead of a root-cause report.

## Guardrails

- Keep findings evidence-based and cite file and line locations when available.
- Do not access unrelated repositories or broad user history.
- Do not expose credentials, tokens, private URLs, or sensitive git metadata.
- Do not claim a commit or pull request caused a bug unless the source diff supports that conclusion.
- Do not edit code during an investigation unless Jeff separately asks for implementation.
- Be explicit when an unexplored system, dependency, log source, or environment prevents confirmation.
