# Todo API SDLC Presentation: Current State

## Scope

There is no existing HTML presentation under `docs/`. The repository does
contain a Todo API, its SDLC artifacts, and presentation guidance.

## Evidence

- `docs/demo.md` proposes a feature-focused demo answering what, why, how,
  and impact, prioritizing the demonstration over technical detail.
- `docs/sdlc/simple-python-todo-api-checkpoint.md` records the Todo API's
  completed stages, historical verification and CI, and local-only review.
- `docs/specs/simple-python-todo-api-target-state.md` specifies a local
  FastAPI service with CRUD, validation, and process-local memory.
- `.github/skills/jeff-sdlc-orchestrator-skill/SKILL.md` describes the
  current staged workflow and approval gates. It is modified in this checkout.
- `app/` and `tests/` contain the implementation and verification cases.

The documented Todo API evidence describes a past run. The older
`docs/todo-api-sdlc-flow.md` is a proposal and differs from the implemented
architecture; it must not be presented as the current call flow.
