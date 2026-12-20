# Real CrewAI SDLC Journey with Embedded Subtitles — Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task.

**Goal:** Record one E2E journey that runs the real CrewAI SDLC with a live LLM, drives the generated Todo API with model-backed browser steps, and delivers a captioned MP4 plus Allure results.

**Architecture:** A Python `build_llm()` factory injects the OpenCode Console Go endpoint into `CrewStageRunner` when `OPENCODE_API_KEY` is set. A Node e2e test spawns the real CLI through start/approve/resume, then uses `agent.act` on Swagger UI. The existing reporter generates VTT from `test.step` beats, muxes a captioned MP4 via `ffmpeg-static`, and attaches all artifacts to Allure. Design: `docs/plans/2026-12-20-real-agent-journey-captions-design.md`.

**Tech Stack:** Python 3.13, CrewAI 1.15.54, e2e 0.26.1, Node 24, ffmpeg-static, allure-commandline.

Working directory: `D:/dev/crewai-demo/.worktrees/crewai-sdlc-poc`. Credentials are read from the environment only; never written to files.

---

### Task 1: CrewAI LLM factory

**Files:**
- Create: `crewai_sdlc_poc/src/crewai_sdlc_poc/llm.py`
- Create: `crewai_sdlc_poc/tests/test_llm.py`

**Step 1: Write the failing test**

```python
import pytest

from crewai_sdlc_poc.llm import build_llm


def test_build_llm_returns_none_without_key(monkeypatch):
    monkeypatch.delenv("OPENCODE_API_KEY", raising=False)
    assert build_llm() is None


def test_build_llm_uses_go_endpoint_and_hy4_flash(monkeypatch):
    monkeypatch.setenv("OPENCODE_API_KEY", "test-key")
    monkeypatch.delenv("MODEL", raising=False)
    llm = build_llm()
    assert llm is not None
    assert llm.model == "hy4-flash"
    assert llm.base_url == "https://opencode.ai/inference/go/openai/v1"
```

**Step 2: Verify it fails**

Run: `python -m pytest -q crewai_sdlc_poc/tests/test_llm.py`
Expected: FAIL — module `crewai_sdlc_poc.llm` not found.

**Step 3: Implement**

```python
"""Optional real-LLM factory for the SDLC workflow."""

import os

from crewai import LLM

GO_OPENAI_BASE_URL = "https://opencode.ai/inference/go/openai/v1"
DEFAULT_MODEL = "hy4-flash"
SESSION_HEADER = "crewai-sdlc-e2e"


def build_llm() -> LLM | None:
    """Return a CrewAI LLM backed by OpenCode Console Go, or None when unconfigured."""
    key = os.getenv("OPENCODE_API_KEY", "").strip()
    if not key:
        return None
    model = os.getenv("MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL
    model = model.removeprefix("opencode-go/").removeprefix("openai/")
    return LLM(
        model=f"openai/{model}",
        api_key=key,
        base_url=GO_OPENAI_BASE_URL,
        extra_headers={
            "x-opencode-session": SESSION_HEADER,
            "User-Agent": "crewai-sdlc-poc/1.0",
        },
        temperature=0,
    )
```

**Step 4: Verify it passes**

Run: `python -m pytest -q crewai_sdlc_poc/tests/test_llm.py`
Expected: 2 passed.

**Step 5: Commit**

```bash
git add crewai_sdlc_poc/src/crewai_sdlc_poc/llm.py crewai_sdlc_poc/tests/test_llm.py
git commit -m "feat: add opt-in CrewAI LLM factory for OpenCode Console"
```

---

### Task 2: Wire the CLI default runner to the factory

**Files:**
- Modify: `crewai_sdlc_poc/src/crewai_sdlc_poc/cli.py`
- Modify: `crewai_sdlc_poc/tests/test_cli.py`

**Step 1: Write the failing test**

Append to `crewai_sdlc_poc/tests/test_cli.py`:

```python
def test_default_runner_factory_uses_build_llm(monkeypatch):
    from crewai_sdlc_poc import cli

    sentinel = object()
    monkeypatch.setattr(cli, "build_llm", lambda: sentinel)
    runner = cli._default_runner_factory()
    assert runner._agents is not None
    assert getattr(runner, "_llm", sentinel) is sentinel
```

Inspect `CrewStageRunner.__init__` in `crews/sdlc_crews.py` and adjust the attribute name in the assertion to the actual field holding the llm (do not change production code just to satisfy the test).

**Step 2: Verify it fails**

Run: `python -m pytest -q crewai_sdlc_poc/tests/test_cli.py::test_default_runner_factory_uses_build_llm`
Expected: FAIL — `_default_runner_factory` not defined.

**Step 3: Implement**

In `cli.py`:
- import `build_llm` from `crewai_sdlc_poc.llm`.
- add:

```python
def _default_runner_factory():
    from crewai_sdlc_poc.crews.sdlc_crews import CrewStageRunner

    return CrewStageRunner(build_llm())
```

- in `_execute`, change `runner = (runner_factory or CrewStageRunner)()` to
  `runner = (runner_factory or _default_runner_factory)()`.

**Step 4: Verify**

Run: `python -m pytest -q crewai_sdlc_poc/tests/test_cli.py crewai_sdlc_poc/tests/test_llm.py`
Expected: all pass (injected fake runners in existing tests remain unaffected).

**Step 5: Commit**

```bash
git add crewai_sdlc_poc/src/crewai_sdlc_poc/cli.py crewai_sdlc_poc/tests/test_cli.py
git commit -m "feat: use real CrewAI runner when a provider key is configured"
```

---

### Task 3: Subtitle mux helper with unit test

**Files:**
- Create: `scripts/embed-subtitles.mjs`
- Create: `tests/embed-subtitles.test.mjs`
- Modify: `package.json`, `package-lock.json` (install `ffmpeg-static`)

**Step 1: Install package**

```bash
npm install --save-dev ffmpeg-static
```

**Step 2: Write the failing test**

```js
import assert from 'node:assert/strict';
import test from 'node:test';
import { buildFfmpegArgs } from '../scripts/embed-subtitles.mjs';

test('buildFfmpegArgs muxes WebM and VTT into a captioned MP4', () => {
  const args = buildFfmpegArgs({
    videoPath: 'in/video.webm',
    vttPath: 'in/subtitles.vtt',
    outputPath: 'out/captioned.mp4',
  });
  assert.deepEqual(args.slice(0, 2), ['-y', '-i']);
  assert.ok(args.includes('in/video.webm'));
  assert.ok(args.includes('in/subtitles.vtt'));
  assert.ok(args.includes('mov_text'));
  assert.equal(args.at(-1), 'out/captioned.mp4');
});
```

**Step 3: Verify it fails**

Run: `node --test tests/embed-subtitles.test.mjs`
Expected: FAIL — module not found.

**Step 4: Implement**

```js
export function buildFfmpegArgs({ videoPath, vttPath, outputPath }) {
  return [
    '-y',
    '-i', videoPath,
    '-i', vttPath,
    '-map', '0:v:0',
    '-map', '0:a?',
    '-map', '1:s:0',
    '-c:v', 'libx264',
    '-preset', 'veryfast',
    '-c:a', 'aac',
    '-c:s', 'mov_text',
    '-metadata:s:s:0', 'language=eng',
    outputPath,
  ];
}

export async function embedSubtitles({ ffmpegPath, videoPath, vttPath, outputPath, spawn }) {
  const run = spawn ?? ((cmd, args, opts) => import('node:child_process').then((cp) => {
    const child = cp.spawn(cmd, args, opts);
    return new Promise((resolve) => {
      child.on('error', () => resolve(1));
      child.on('close', (code) => resolve(code ?? 1));
    });
  }));
  try {
    const code = await run(ffmpegPath, buildFfmpegArgs({ videoPath, vttPath, outputPath }), {
      stdio: 'ignore', timeout: 120_000,
    });
    return code === 0;
  } catch {
    return false;
  }
}
```

**Step 5: Verify and commit**

Run: `node --test tests/embed-subtitles.test.mjs` → 1 pass.
Commit: `git add scripts/embed-subtitles.mjs tests/embed-subtitles.test.mjs package.json package-lock.json && git commit -m "feat: add ffmpeg subtitle mux helper"`

---

### Task 4: Attach captioned MP4 in the reporter

**Files:**
- Modify: `scripts/allure-reporter.mjs`
- Modify: `tests/allure-reporter.test.mjs`

**Step 1: Write the failing test**

Add to the existing reporter test, after the original assertions:

```js
// The captioned MP4 is added when a stub ffmpeg succeeds.
assert.ok(files.some((file) => file.endsWith('-captioned.mp4')));
assert.ok(allure.attachments.some((a) => a.type === 'video/mp4'));
```

Provide a stub ffmpeg path via an env var or injected option that creates the output file; keep existing tests passing. If the reporter cannot be injected cleanly, add an optional `ffmpegPath` property on `allureReporter` defaulting to the `ffmpeg-static` binary, and set it to the stub path in the test.

**Step 2–3: Implement**

In `scripts/allure-reporter.mjs`:
- import `ffmpegPath` from `ffmpeg-static` and `embedSubtitles` from `./embed-subtitles.mjs`.
- after writing the VTT, call `embedSubtitles({ ffmpegPath: allureReporter.ffmpegPath ?? ffmpegPath, videoPath: videoSource, vttPath: path.join(resultsDir, vttName), outputPath: path.join(resultsDir, `${id}-captioned.mp4`) })`.
- on success, add attachment `{ name: 'journey video with subtitles', type: 'video/mp4', source: `${id}-captioned.mp4` }`.

**Step 4: Verify**

Run: `node --test tests/*.test.mjs` → all pass.

**Step 5: Commit**

`git commit -m "feat: attach captioned MP4 to Allure results"`

---

### Task 5: Real CrewAI SDLC journey test

**Files:**
- Create: `tests/crewai-sdlc-journey.e2e.ts`

**Step 1: Write the test**

Use `node:child_process` `execFile` promisified. Helper:

```ts
import { execFile } from 'node:child_process';
import { promisify } from 'node:util';
import { test, expect } from 'e2e';

const runCli = promisify(execFile);

test('CrewAI builds the Todo API SDLC', { tags: ['live_sdlc'] }, async ({ app, browser, request }) => {
  const stateRoot = process.env.E2E_SDLCT_STATE_ROOT!;
  const reportsDir = process.env.E2E_SDLCT_REPORTS_DIR!;
  const cli = (args: string[]) => runCli(process.env.PYTHON!, [
    '-m', 'crewai_sdlc_poc.cli', ...args,
    '--state-root', stateRoot, '--reports-dir', reportsDir,
  ], { cwd: process.cwd(), timeout: 900_000, maxBuffer: 20_000_000 });

  let workflowId = '';
  await test.step('Start the CrewAI workflow', async () => {
    const { stdout } = await cli(['start', '--objective', 'Build a Todo REST API']);
    workflowId = JSON.parse(stdout).workflow_id;
  });
  await test.step('Approve architecture', async () => {
    await cli(['approve', '--workflow-id', workflowId, '--kind', 'architecture', '--action', 'APPROVE']);
  });
  await test.step('Resume the build, validation and review', async () => {
    await cli(['resume', '--workflow-id', workflowId]);
  });
  await test.step('Approve final', async () => {
    await cli(['approve', '--workflow-id', workflowId, '--kind', 'final', '--action', 'APPROVE']);
  });
  await test.step('Complete the workflow', async () => {
    await cli(['resume', '--workflow-id', workflowId]);
  });
  await test.step('Use the generated Todo API', async () => {
    await app.open('/docs');
    await agent.act('Create a todo titled {title} in POST /todos', { params: { title: 'live-sdlc todo' } });
  });

  const state = JSON.parse(await readFile(`${stateRoot}/${workflowId}/workflow.json`, 'utf8'));
  expect(state.status).toBe('completed');
  await expect(browser.locator('.swagger-ui')).toBeVisible();
});
```

Add `agent` to the test args and import `readFile` from `node:fs/promises`. Use `unique()` for the todo title so replay caching still works. If the generated app is not served at `/docs` by the config's existing uvicorn command, set `app.url` to the generated app path in the test via a per-test target or start a second uvicorn command; do not fake the API.

**Step 2: Run with real model**

```bash
$key=[Environment]::GetEnvironmentVariable('OPENCODE_API_KEY','User'); $env:OPENAI_API_KEY=$key; $env:OPENAI_API_BASE='https://opencode.ai/inference/go/openai/v1'; $env:MODEL='openai/hy4-flash'; npx e2e run tests/crewai-sdlc-journey.e2e.ts --video on
```

Expected: PASS, `workflow.json` completed, video + captioned MP4 produced. Iterate on prompts/selectors from trace; do not weaken assertions or remove beats.

**Step 3: Commit**

`git commit -m "test: record real CrewAI SDLC journey for Todo API"`

---

### Task 6: Docs and final verification

**Files:** Modify `README.md`, `.gitignore` if needed.

Add a README section documenting the real journey command, required `OPENCODE_API_KEY`, that it spends model credits, the captioned MP4 location, and that no key is written to artifacts. Run all verification:

```
node --test tests/*.test.mjs
python -m pytest -q crewai_sdlc_poc/tests/test_llm.py crewai_sdlc_poc/tests/test_cli.py
npx e2e run tests/crewai-sdlc-journey.e2e.ts --video on
npm run report:allure
```

Secret scan generated artifacts. Commit docs: `docs: document real CrewAI SDLC journey with captions`.

---

### Completion checklist

- [ ] `build_llm()` returns None without a key and a Go-backed LLM with one.
- [ ] Real journey reaches `completed` with actual CrewAI agent output.
- [ ] VTT + captioned MP4 exist; Allure attaches MP4, WebM, VTT.
- [ ] No credential value in any file or report.
