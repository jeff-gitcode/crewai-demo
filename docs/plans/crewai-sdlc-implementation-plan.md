# CrewAI SDLC Implementation Plan

Status: draft, pending review of `docs/specs/crewai-sdlc-gap-analysis.md` and the open decisions. No implementation started.

## Phase 1: Read-only tools (G1)

- Files: `crewai_app/sdlc/tools.py` (new), `crewai_app/sdlc/agents.py`.
- Add CrewAI tools for repository read (list, read, search with `rg`) scoped to the `repository` path.
- Give `discover`, `specify`, and `plan` agents these tools. Other agents stay at `tools=[]`.
- Tests: `tests/test_crewai_sdlc.py` gets a case that the discover agent receives the read tools and the implement agent receives none. Stub LLM, no API key.
- Rollback: remove the tool list from `build_agent`.

## Phase 2: Full mode with approval gates (G3)

- Files: `crewai_app/sdlc/flow.py`, `crewai_app/sdlc/policy.py`.
- Replace the `full` error with a loop over stages. Stop at specification, implementation, backlog, and deployment approvals, as the orchestrator skill requires.
- Reuse `prerequisite_gate` and checkpoints. Each stop writes a checkpoint and returns.
- Tests: a stub-LLM run goes discover, specify, then stops at the specification gate; a second run with `--approval` continues.

## Phase 3: Role mapping (G2)

- Files: `crewai_app/sdlc/models.py`, `crewai_app/sdlc/agents.py`.
- Map the 9 roles onto the existing stages, or add the missing roles, per decision 1. Do not rename stages used in checkpoints without a migration.
- Tests: existing checkpoint files still load.

## Phase 4: Implementation and PR (G4, guarded)

- Only after Phase 2 approval. Implement agent gets write tools limited to the feature branch, plus `gh pr create`.
- Gate: explicit implementation approval per run. No push or merge without a separate approval.
- Tests: write tools refuse paths outside the repository and refuse `master`.

## Phase 5: Kanban sync (G5)

- Use the existing `kanban_sequence` output and the `gh project item-edit` pattern from `jeff-project-generator-skill`.
- Each card move is a logged, approved action. Verify with `gh project item-list` after each write.

## Phase 6: End-to-end test (G7)

- One stub-LLM test that drives the flow through discover, specify, plan, and the first gate, asserting prompts and artifacts. Keep it offline.

## Verification per phase

- `uv run pytest tests/test_crewai_sdlc.py tests/test_crewai_setup.py tests/test_sdlc_skill_contract.py`
- `uv run ruff check crewai_app tests`

## Out of scope for this plan

- CodeGraph and OpenSpec integration (G6).
- Live deployment.
- Any change to the Notes API demo or to `.github/workflows`.
