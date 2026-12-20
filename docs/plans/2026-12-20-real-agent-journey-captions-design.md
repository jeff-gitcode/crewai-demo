# Real CrewAI SDLC Journey with Embedded Subtitles — Design

Date: 2026-12-20
Status: Approved (replaces the earlier agent-driven-browser-only design)

## Goal

Make the recorded E2E journey genuinely real: it runs the **actual CrewAI SDLC Flow** with a
live LLM (`hy4-flash` through OpenCode Console Go), produces the Todo API, then drives that
generated app in the browser with model-backed `agent.act` steps. Deliver one captioned MP4
(soft subtitles embedded) plus an Allure report with the same named steps.

## Non-goals

- No changes to the Python orchestration logic beyond an opt-in LLM factory.
- No burned-in subtitles; captions stay a selectable track.
- No credentials in source, config, reports, video, or docs.

## Environment facts (verified)

- `OPENCODE_API_KEY` is set at User scope from the user's key file; a CrewAI `LLM` using
  `model="openai/hy4-flash"`, `base_url="https://opencode.ai/inference/go/openai/v1"`, and
  `extra_headers={"x-opencode-session": ...}` successfully returned `OK`.
- Go requires a stable `x-opencode-session` header and a non-generic user agent.
- e2e is configured with `opencodeConsole('go/hy4-flash')` and its login works.
- ffmpeg is not installed on the host; `ffmpeg-static` will be added as a dev dependency.

## Architecture

### 1. CrewAI LLM factory (production)

Create `crewai_sdlc_poc/src/crewai_sdlc_poc/llm.py`:

- `build_llm()` returns `None` unless `OPENCODE_API_KEY` is set (preserving all existing
  deterministic tests).
- When set, returns `crewai.LLM(model=f"openai/{MODEL or 'hy4-flash'}", api_key=<key>,
  base_url="https://opencode.ai/inference/go/openai/v1", extra_headers={
  "x-opencode-session": "crewai-sdlc-e2e", "User-Agent": "crewai-sdlc-poc/1.0"})`.
- `cli.main` default runner factory becomes `lambda: CrewStageRunner(build_llm())`;
  injected fake runners in tests remain untouched.

### 2. Single real journey test

Create `tests/crewai-sdlc-journey.e2e.ts` (tag `live_sdlc`), with named `test.step` beats:

1. **Start the CrewAI workflow** — spawn
   `python -m crewai_sdlc_poc.cli start --objective "Build a Todo REST API"` with a temp
   `--state-root` and `--reports-dir`; env includes `OPENAI_API_KEY` and
   `OPENAI_API_BASE` (Go OpenAI-compatible base) plus `MODEL=openai/hy4-flash`. Wait for
   architecture pause; parse CLI JSON.
2. **Approve architecture** — spawn `approve --kind architecture --action APPROVE`.
3. **Resume the build, validation and review** — spawn `resume`; assert final gate.
4. **Approve final** — spawn `approve --kind final --action APPROVE`.
5. **Complete the workflow** — spawn `resume`; assert `workflow.json` status `completed`.
6. **Use the generated Todo API** — `app.open('/docs')` against the generated app served by
   the runner (or a uvicorn command), then `agent.act` goals for create/list/read/update/
   delete with `params` for id and title; verify with locator/`request` assertions.

All assertions remain at the end of the test. CLI subprocesses use bounded timeouts and
include stdout/stderr in failures. The e2e agent uses the already configured
`opencodeConsole('go/hy4-flash')`.

### 3. Captions and mux

- `scripts/subtitles.mjs` (existing) produces WebVTT from `test.step` timings.
- Add `ffmpeg-static` dev dependency and `scripts/embed-subtitles.mjs` exporting
  `embedSubtitles({ffmpegPath, videoPath, vttPath, outputPath, timeoutMs})`, spawning ffmpeg
  with `-c:v libx264 -c:a aac -c:s mov_text`, capturing stderr, honoring a timeout, never
  throwing into the run.
- `scripts/allure-reporter.mjs` calls the mux after copying WebM/VTT and attaches the
  captioned MP4 (`video/mp4`) alongside the originals.

### 4. Config and docs

- Register the `live_sdlc` marker in `pytest.ini`/`pyproject.toml` if needed and keep it
  out of default runs; run explicitly with `npx e2e run tests/crewai-sdlc-journey.e2e.ts`.
- `.gitignore`: ignore generated `.e2e/`, `allure-results/`, `allure-report/` (already partly
  done); ensure no state/reports dir from the subprocess are committed.
- README: document the real-LLM journey, that it spends credits, how to set
  `OPENCODE_API_KEY`, and that no key is written to artifacts.

## Data flow

```
OPENCODE_API_KEY (env only) -> build_llm() -> real CrewAI agents -> generated Todo app
CLI subprocesses -> e2e test.step beats -> report.json -> VTT + WebM
                                      -> ffmpeg mux -> captioned MP4 -> Allure attachments
```

## Verification

- `node --test tests/*.test.mjs` passes (existing + new mux tests).
- `npx e2e run tests/crewai-sdlc-journey.e2e.ts --video on` passes with real model calls;
  `workflow.json` shows `completed` and real artifacts.
- `allure-results/*-captioned.mp4` has a subtitle stream; Allure result lists MP4, WebM,
  VTT attachments; `npm run report:allure` builds the report.
- Secret scan of docs/artifacts finds no key values.

## Risks

- Real LLM cost/latency and nondeterminism: bounded subprocess timeouts; capture full logs on
  failure; retry only after fixing prompts, not blindly.
- CrewAI structured outputs may fail on some models; `hy4-flash` verified for a basic call,
  validate structured output early.
- Caption failure must never fail the e2e run (reporter catches it).
- `ffmpeg-static` binary size is dev-only.
