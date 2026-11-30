# Todo API SDLC Presentation Implementation Plan

**Status:** Approved by the user.

## Prerequisites and scope

- Approved specification: `docs/specs/todo-api-sdlc-presentation-target-state.md`.
- Produce `docs/todo-api-sdlc-demo.html`; do not change the Todo API, deploy,
  create GitHub resources, or call external services.
- Preserve existing uncommitted changes, including `docs/demo.md` and the
  orchestrator skill.

## Slide narrative

1. **Purpose:** what the SDLC skill does and why staged delivery helps.
2. **Workflow:** discovery, specification, approval, plan, approval,
   implementation, test, CI/CD, and review; clearly mark backlog and
   deployment as optional and approval-gated.
3. **Artifacts:** map the Todo API's recorded specification, plan, code,
   tests, and review to repository evidence.
4. **API demo:** prominently show the static `POST /todos` example and
   `201` response from `tests/test_api.py`, followed by the CRUD flow.
5. **How it works:** show the actual FastAPI route, Pydantic validation,
   and locked in-memory store; avoid the older proposed service layer.
6. **Outcome and boundaries:** label checkpoint test and CI results as
   historical; show local-only scope, nonpersistent memory, no
   authentication, and recorded warnings.

## Implementation tasks

1. Apply the user-level `frontend-design` skill to establish a visual
   direction suited to engineering teams and the demo-first guidance in
   `docs/demo.md`.
2. Build the six-slide deck as a single HTML file with inline CSS and
   JavaScript, no network dependencies, and concise source references.
3. Add visible previous/next controls and keyboard navigation. Provide
   semantic structure, accessible names, focus styling, reduced-motion
   behavior, and responsive layouts.
4. Review every claim, command, status, and example against the current
   source and historical checkpoint. Do not invent business metrics.

## Verification and acceptance

- Open the HTML locally in a browser with network access unnecessary; verify
  all slides, both navigation methods, boundary behavior, and source links.
- Inspect desktop and narrow mobile layouts, readable content, focus
  indicators, and reduced-motion behavior. Record any checks that cannot run.
- Check the static create example and responses against `tests/test_api.py`,
  the call flow against `app/`, and historical results against the checkpoint.
- Verify that the deck does not claim a live API, newly run historical tests,
  public deployment, or unsupported business outcomes.
- No migration or infrastructure change is involved. Roll back by removing
  only the newly added HTML file if separately authorized.

## Gate

Obtain approval of this plan before implementing the HTML presentation.
