# Todo API SDLC Presentation Discovery

## Scope

Create a standalone HTML presentation demonstrating how the SDLC skill can
guide delivery of the Todo API, using `docs/demo.md` as the presentation
guidance. This discovery does not authorize implementation or deployment.

## Evidence

- `docs/demo.md` asks a demo to explain what, why, how, and impact, with the
  demonstration occupying most of the slide. Its example metrics are
  illustrative, not evidence about the Todo API.
- `.github/skills/jeff-sdlc-orchestrator-skill/SKILL.md` describes staged
  discovery, specification, planning, implementation, testing, CI/CD, review,
  and optional deployment, with human approval gates. The skill file has
  uncommitted changes in this checkout; its current contents are the evidence
  for the workflow described here.
- `docs/sdlc/simple-python-todo-api-checkpoint.md` records the Todo API's
  completed stages, approvals, historical local test and CI results, and a
  local-demo-only review decision. These are historical records, not newly
  executed verification. No backlog item was requested for that run.
- `docs/specs/simple-python-todo-api-target-state.md` records the approved
  local-only contract and limitations. `app/main.py`, `app/models.py`, and
  `app/store.py` implement routes, validation, and an in-memory store;
  `tests/test_api.py` and `tests/test_store.py` cover HTTP and storage behavior.
- Commit `300f841` introduced the application, tests, Dockerfile, and CI;
  later commits recorded CI and review evidence. PR #1 merged the Todo API.
  The earlier `docs/todo-api-sdlc-flow.md` is a proposal, not a description of
  every implemented component: the current application has no separate
  service or repository interface.

## Candidate demo flow

1. Show an SDLC request for a local Todo API and the staged approval gates.
2. Show the resulting specification, plan, implementation, and test evidence.
3. Demonstrate a Todo CRUD request and response, grounded in the actual API.
4. Present the recorded local-demo outcome and its limitations: process-local
   data, no authentication, and no approved cloud deployment.

## Affected files and dependencies

- Source guidance: `docs/demo.md` and the SDLC skill.
- Evidence: Todo API specifications, checkpoint, application, and tests.
- Output: an HTML presentation; its destination and number of slides remain to
  be specified. `frontend-design` is installed as a user-level design skill.
- No existing HTML presentation was found under `docs/`.

## Unknowns and risks

- Audience, slide count, output filename, and whether the demo should use a
  live service or a static example need specification.
- Do not imply historical tests were rerun, a deployment occurred, or a
  measurable business outcome was achieved without supporting evidence.
- The source demo guidance and SDLC skill are currently uncommitted changes;
  preserve them.

## Next stage

Specify the presentation and resolve the open decisions before requesting
specification approval. Do not start implementation at the discovery boundary.
