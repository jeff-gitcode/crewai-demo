# Todo API SDLC Presentation: Target State

**Status:** Approved by the user.

## Purpose and audience

Provide engineering teams with a static, evidence-based HTML slide deck
showing how the SDLC skill can guide a local Todo API from discovery through
implementation, verification, and review.

## Functional requirements

- Deliver a standalone HTML file, proposed at `docs/todo-api-sdlc-demo.html`,
  with multiple navigable slides and embedded styling and scripts.
- Explain what the SDLC skill does, why a staged workflow helps, how it
  operates, and what the recorded Todo API run delivered.
- Show the actual workflow and approval gates, distinguishing optional
  backlog and deployment from stages recorded for the Todo API.
- Include a prominent static API demo showing a representative request and
  response consistent with the implemented `/todos` contract.
- Present the implementation and test flow accurately, including FastAPI,
  Pydantic, the in-memory store, and the relevant test evidence.
- Show recorded outcomes as historical evidence, not as newly run tests or
  live deployment. Include the local-only, nonpersistent, unauthenticated
  limitations and relevant recorded warnings.
- Provide concise source references for claims; do not invent performance,
  adoption, time-saving, or business-impact metrics.
- Use `docs/demo.md` as design guidance: emphasize the demo, explain the
  problem and value, and keep technical detail focused on the audience.

## Quality and verification

- Work locally without a running API, network connection, or external assets.
- Support keyboard navigation and visible navigation controls; provide
  accessible labels, visible focus, readable contrast, and reduced motion.
- Render legibly at common desktop and mobile viewport sizes.
- Verify slide navigation, responsive rendering, and displayed claims against
  the cited source files. Record any unverified behavior.

## Security and operations

Use static example data only; do not expose secrets, call external services,
modify the API, create GitHub resources, or deploy anything.

## Assumptions and decisions

- The user selected engineering teams, multiple slides, and a static demo.
- The output path above is proposed and subject to approval.
- Slide count, visual treatment, and exact navigation design are implementation
  choices to be settled in the plan while preserving these requirements.
