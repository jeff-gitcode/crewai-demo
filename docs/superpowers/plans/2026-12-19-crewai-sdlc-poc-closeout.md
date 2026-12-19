# CrewAI SDLC POC Closeout Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:subagent-driven-development` or `superpowers:executing-plans` after plan approval.

**Goal:** Close the remaining POC blockers and verify the real Docker and real LLM paths without fabricating success.

**Architecture:** Keep the existing Flow, state, deterministic tools, and agent/crew structure. Add a configurable validation image, explicit rejection revision flow, approval evidence presentation, and opt-in live provider kickoff tests.

**Tech Stack:** Python 3.13, CrewAI 1.15.54, FastAPI, pytest, Ruff, Docker, Pydantic 2.

**Spec:** `docs/crewai-poc/Complete Claude Code prompt.md`

## Global Constraints

- Never claim live LLM success without a real provider credential and real kickoff evidence.
- Docker validation must use an image containing Ruff, pytest, FastAPI, and httpx.
- Never place provider secrets in source, images, logs, or committed reports.
- Architecture and final rejection must return to revision and preserve user feedback.
- Approval output must show artifacts, test results, and review findings.
- Preserve existing state and Flow behavior outside the closeout scope.

## Review Focus

- Docker image tooling is available and validation uses the configured image.
- Rejection does not advance workflow; it returns to requirements or architecture and preserves feedback.
- Approval output includes design, implementation, tests, and review findings.
- Live LLM kickoff records provider/model status and real command evidence.
- Provider credentials are masked and never written to reports.

---

## Task 1: Add configurable Docker validation image

**Files:**
- Create: `crewai_sdlc_poc/Dockerfile.validation`
- Modify: `crewai_sdlc_poc/src/crewai_sdlc_poc/tools/sandbox_tools.py`
- Create: `crewai_sdlc_poc/tests/test_validation_image.py`

- [ ] Add `docker_image` configuration to environment/settings.
- [ ] Add `Dockerfile.validation` with Python 3.13 plus Ruff, pytest, FastAPI, httpx, and project dependencies.
- [ ] Add a build script or Make target with exact command.
- [ ] Build and run the image locally.
- [ ] Verify compileall, Ruff, pytest, and readiness run inside it.
- [ ] Commit Docker changes and tests.

## Task 2: Implement rejection revision loop

**Files:**
- Modify: `crewai_sdlc_poc/src/crewai_sdlc_poc/flows/sdlc_flow.py`
- Modify: `crewai_sdlc_poc/src/crewai_sdlc_poc/cli.py`
- Create: `crewai_sdlc_poc/tests/test_rejection_revision.py`

- [ ] Add architecture rejection feedback to state.
- [ ] Route architecture rejection back to architecture revision, not failed completion.
- [ ] Add final rejection feedback to state.
- [ ] Route final rejection back to implementation or review as specified.
- [ ] Prevent execution past rejected gates.
- [ ] Test rejection and revision paths.
- [ ] Commit implementation and tests.

## Task 3: Add approval evidence presentation

**Files:**
- Modify: `crewai_sdlc_poc/src/crewai_sdlc_poc/flows/sdlc_flow.py`
- Modify: `crewai_sdlc_poc/src/crewai_sdlc_poc/cli.py`
- Create: `crewai_sdlc_poc/tests/test_approval_evidence.py`

- [ ] Add artifact paths to approval report data.
- [ ] Include test summary and review findings.
- [ ] Include architecture approval context and final approval context.
- [ ] Test that approve/reject commands show the required evidence.
- [ ] Commit implementation and tests.

## Task 4: Add opt-in live CrewAI kickoff test

**Files:**
- Create: `crewai_sdlc_poc/tests/test_live_crewai_optional.py`
- Modify: `crewai_sdlc_poc/README.md`
- Modify: `crewai_sdlc_poc/reports/cli-command-evidence.json`

- [ ] Add opt-in test gated by `CREWAI_LIVE_TEST=true`.
- [ ] Require one provider credential and `MODEL`.
- [ ] Run one real CrewAI stage construction/kickoff.
- [ ] Record provider/model and command evidence without secrets.
- [ ] Mark test skipped when credentials are absent.
- [ ] Commit test and documentation.

## Task 5: Final closeout verification

**Files:**
- Modify: `crewai_sdlc_poc/docs/execution-report.md`
- Modify: `crewai_sdlc_poc/README.md`

- [ ] Run full pytest.
- [ ] Run Ruff and compileall.
- [ ] Build and run Docker validation image.
- [ ] Run API CRUD/OpenAPI smoke.
- [ ] Run live CrewAI test only when approved credentials are supplied.
- [ ] Regenerate evidence reports without provider secrets.
- [ ] Re-run final whole-branch review.
- [ ] Mark POC complete only if real kickoff or an explicitly accepted blocker-free exception is proven.
