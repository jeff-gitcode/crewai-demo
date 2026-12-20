# E2E Journey Video, Subtitles, and Allure Report — Design

Date: 2026-12-20
Status: Approved

## Goal

Produce one recorded Todo CRUD user journey with:

- a WebM video recorded by e2e,
- side-by-side WebVTT subtitles derived from the journey's named steps,
- an Allure report containing the test, its steps, and its artifacts.

## Scope

- One browser journey: Todo CRUD through the generated FastAPI app's Swagger UI (`/docs`).
- No real LLM requirement for the test itself; the configured OpenCode Console model is used only if agent steps are added later.
- No ffmpeg install. Subtitles ship as a `.vtt` beside the video.
- Allure CLI comes from the npm package `allure-commandline`; Java is available in this environment.

## Chosen approach: custom e2e reporter hook

`e2e` has no built-in Allure reporter and no caption feature. A single custom `Reporter`
registered in `e2e.config.ts` uses `onRunFinished(run)` to:

1. read the finished report (`run.report`, `run.outputDir`, `run.artifactsRoot`),
2. generate WebVTT from the video artifact's `startedAt` and each `test.step` step's
   `startedAt`/`durationMs`,
3. write Allure result JSON files and copy attachments into `allure-results/`,
4. redact text with `run.redact()` before writing it.

Alternatives considered: separate npm-chained post-processing scripts (more plumbing, easier
debugging) and HTML-report/JUnit-only output (no subtitles, poor Allure steps). Rejected in
favour of one run producing all artifacts with correct paths.

## Components

### `tests/todo-journey.e2e.ts`

A single test with named beats using `test.step()`: "Open the API documentation", "Create a
todo", "List todos", "Read the created todo", "Update the todo", "Delete the todo". Arrange →
act → assert, all `expect` calls at the end of the relevant step or test, one behavior per
test, no chained state between tests. Drives `http://127.0.0.1:18080/docs` via Chromium.

### `e2e.config.ts` changes

- `video: 'on'`, `trace: 'on'`, `workers: 1` (shared in-memory Todo state).
- `reporters: ['list', junit(), ctrf(), htmlReporter(), allureReporter()]`.
- Keep existing app command that starts uvicorn and the `opencodeConsole('go/hy4-flash')` model.

### `scripts/allure-reporter.ts`

Exports an `allureReporter: Reporter` object and a pure helper for VTT generation so it can
be unit-tested:

- **VTT**: find the attempt's artifact with `kind === 'video'`; its `startedAt` is t0. For
  each step with `api === 'test.step'`, compute cue start = `startedAt - t0`, cue end = next
  step's start or `startedAt + durationMs`. Escape `-->`, newlines, and ensure unique cues.
  Write `<artifact-dir>/subtitles.vtt`.
- **Allure results**: one `allure-results/<uuid>-result.json` per test result. Fields:
  `uuid`, `historyId`, `name`, `fullName`, `status`, `stage: 'finished'`, `start`, `stop`,
  `labels` (epic, feature, suite, tag/framework/language), `steps` from `test.step` steps,
  `description`, `attachments`.
- **Attachments**: copy the WebM, VTT, failure screenshots, and `trace.md` into
  `allure-results/` with generated file names; list them as attachments with `type`
  (`video/webm`, `text/vtt`, `image/png`, `text/markdown`).
- **Status mapping**: `passed → passed`, `failed → failed`, `timed-out`/`interrupted →
  broken`, `skipped → skipped`.
- Guard against missing artifacts/files; never read `.e2e/` files directly through edits —
  only copy them.

### `tests/allure-reporter.test.mjs` (or `.test.ts`)

Small Node test for VTT cue generation and status mapping with fabricated report objects;
runs without launching a browser.

### `package.json` scripts

- `test:e2e`: `e2e run tests/todo-journey.e2e.ts --video on`
- `report:allure`: `allure generate allure-results --clean -o allure-report`
- `verify:journey`: run e2e then allure generation (npm `&&`).

## Outputs

```
.e2e/results/todo-journey-.../attempt-1/video/video.webm
allure-results/<id>-subtitles.vtt  (VTT attached to the Allure result)
allure-results/<uuid>-result.json (+ copied video/VTT attachments)
allure-report/index.html
```

## Verification

- `npx e2e run tests/todo-journey.e2e.ts --video on` passes.
- WebM and `subtitles.vtt` exist; VTT cue count equals the number of `test.step` beats.
- `allure-results/*.json` contains one result with step names matching the test's beats.
- `npm run report:allure` produces `allure-report/index.html`.
- No credentials or secret values in VTT, Allure JSON, video, or README.
- CI guidance: upload `.e2e/results`, `allure-results`, `allure-report`; gate on e2e exit code.

## Risks

- `REPORT_SCHEMA`: e2e is pre-1.0; read fields defensively and pin versions.
- `VIDEO_PRIVACY`: videos mask nothing; no secrets are typed in the journey.
- `FFMPEG_ABSENT`: no embedded captions; ship VTT alongside.
