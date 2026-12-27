# CrewAI SDLC POC Demo Guide

Repository: jeff-gitcode/crewai-demo
Date: 2026-12-25

## What is it?

A Flow-first CrewAI software-delivery POC that turns one objective (for example, "Build a
FastAPI Todo REST API") into a validated Todo API through five specialist agents, real
tool validation in a sandbox, bounded repair, code review, and two human approval gates —
plus a committed, runnable `demo/` folder that shows the resulting API contract without an
LLM credential.

## Why does it matter?

- **Deterministic orchestration:** agents propose; the Flow, validators, command exit codes,
  state guards, and policies decide.
- **Human gates cannot be bypassed:** architecture approval and final approval are persisted
  waiting states checked on every resume.
- **Evidence, not claims:** real compile/lint/test/readiness commands, atomic state, command
  evidence, and Langfuse trace smoke evidence.

## How does it work?

```text
Objective
  -> requirements.md
  -> design.md
  -> HUMAN GATE 1: architecture approval
  -> app/main.py + app/test_*.py
  -> compileall / ruff / pytest / readiness probe
  -> bounded repair (max 3) + code review
  -> HUMAN GATE 2: final approval
  -> completed workflow (workflow.json + approval evidence)
```

The POC lives in `.worktrees/crewai-sdlc-poc/crewai_sdlc_poc` on
`feature/langfuse-local`; architecture and detailed design are in
[`docs/architecture.md`](../architecture.md).

## Demo flow (live walkthrough)

1. **Show the runnable API** (no credentials needed):

   ```bash
   cd demo
   uv run uvicorn app.main:app --host 127.0.0.1 --port 18080
   ```

   Open <http://127.0.0.1:18080/docs> and show `/health`, `POST /todos`, `GET /todos`,
   `PUT /todos/{id}`, `DELETE /todos/{id}`, plus the `404` and `422` responses and the
   `X-Request-ID` header.

2. **Show the contract is verified:**

   ```bash
   uv run --with pytest --with httpx pytest -q
   uv run --with ruff ruff check .
   ```

   Expected: 21 passed; Ruff clean.

3. **Show the end-to-end SDLC evidence:**

   - POC workflow architecture: [`docs/architecture.md`](../architecture.md)
   - Discovery: [`docs/discovery/crewai-sdlc-poc-discovery.md`](../discovery/crewai-sdlc-poc-discovery.md)
   - Current state: [`docs/specs/crewai-sdlc-poc-current-state.md`](../specs/crewai-sdlc-poc-current-state.md)
   - Plan: [`docs/plans/crewai-sdlc-poc-implementation-plan.md`](../plans/crewai-sdlc-poc-implementation-plan.md)
   - Checkpoint: [`docs/sdlc/crewai-sdlc-poc-checkpoint.md`](../sdlc/crewai-sdlc-poc-checkpoint.md)
   - Review: [`docs/sdlc/crewai-sdlc-poc-review.md`](../sdlc/crewai-sdlc-poc-review.md)

4. **Optional POC run** (requires the POC worktree and provider credentials for a real LLM
   run; otherwise deterministic fakes/tests):

   ```bash
   cd .worktrees/crewai-sdlc-poc/crewai_sdlc_poc
   python -m crewai_sdlc_poc.cli start --objective "Build a FastAPI Todo REST API"
   ```

## Before -> Feature -> After

| Before | Feature | After |
|---|---|---|
| Manual multi-step API delivery with ad-hoc checks | CrewAI Flow agents + deterministic validation, repair, review, and approval gates | Reproducible, resumable SDLC workflow with auditable state and evidence |
| Demo/fallback app only in an ignored worktree | Committed `demo/` app + tests + Orca-style docs | Runnable API contract from `master` plus reviewable SDLC record |

## Key takeaway

Agents propose, deterministic code decides, humans approve — and the result is a runnable,
tested Todo API with an auditable SDLC trail.
