# E2E Journey Video, Subtitles, and Allure Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task.

**Goal:** Produce a recorded Todo CRUD journey with WebM video, WebVTT subtitles generated from named steps, and an Allure report containing steps and artifacts.

**Architecture:** A single custom e2e `Reporter` reads the finished report in `onRunFinished`, writes `subtitles.vtt` from step timings, and emits Allure result JSON plus copied attachments into `allure-results/`. A separate journey test uses `test.step()` beats so the same labels become subtitle cues and Allure steps. No ffmpeg; subtitles ship beside the video. Design: `docs/plans/2026-12-20-e2e-journey-video-allure-design.md`.

**Tech Stack:** e2e 0.26.1, Node 24, ES modules, node:test, `allure-commandline`, Java 23 (available).

Working directory for all commands: `D:/dev/crewai-demo/.worktrees/crewai-sdlc-poc`.

---

### Task 1: WebVTT generator with unit test

**Files:**
- Create: `scripts/subtitles.mjs`
- Create: `tests/subtitle-helpers.test.mjs`

**Step 1: Write the failing test**

```js
import assert from 'node:assert/strict';
import test from 'node:test';
import { buildVtt } from '../scripts/subtitles.mjs';

test('buildVtt emits one cue per test.step in order', () => {
  const vtt = buildVtt({
    videoStartedAt: '2026-12-20T02:00:00.000Z',
    steps: [
      { api: 'app.open', label: '/docs', startedAt: '2026-12-20T02:00:00.100Z', durationMs: 50 },
      { api: 'test.step', label: 'Create a todo', startedAt: '2026-12-20T02:00:01.000Z', durationMs: 2000 },
      { api: 'test.step', label: 'List todos', startedAt: '2026-12-20T02:00:04.000Z', durationMs: 1000 },
    ],
  });
  assert.match(vtt, /^WEBVTT\n\n/);
  assert.match(vtt, /00:00:01\.000 --> 00:00:04\.000\nCreate a todo/);
  assert.match(vtt, /00:00:04\.000 --> 00:00:05\.000\nList todos/);
  assert.equal((vtt.match(/--> /g) ?? []).length, 2);
});

test('buildVtt escapes arrow-shaped text and returns empty for no beats', () => {
  const vtt = buildVtt({
    videoStartedAt: '2026-12-20T02:00:00.000Z',
    steps: [{ api: 'test.step', label: 'x --> y', startedAt: '2026-12-20T02:00:00.000Z', durationMs: 500 }],
  });
  assert.match(vtt, /x --&gt; y/);
  assert.equal(buildVtt({ videoStartedAt: '2026-12-20T02:00:00.000Z', steps: [] }), '');
});
```

**Step 2: Run it and verify it fails**

Run: `node --test tests/subtitle-helpers.test.mjs`
Expected: FAIL with "Cannot find module '../scripts/subtitles.mjs'".

**Step 3: Implement the helper**

```js
function timestamp(ms) {
  const total = Math.max(0, Math.round(ms));
  const hours = Math.floor(total / 3600000);
  const minutes = Math.floor((total % 3600000) / 60000);
  const seconds = Math.floor((total % 60000) / 1000);
  const millis = total % 1000;
  return `${String(hours).padStart(2, '0')}:${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}.${String(millis).padStart(3, '0')}`;
}

function escapeText(text) {
  return String(text ?? '').replaceAll('-->', '--&gt;').replace(/\r\n|\r|\n/g, ' ');
}

export function buildVtt({ videoStartedAt, steps }) {
  const beats = (steps ?? []).filter(
    (step) => step?.api === 'test.step' && step.startedAt && !Number.isNaN(Date.parse(step.startedAt)),
  );
  if (!videoStartedAt || beats.length === 0) return '';
  const t0 = Date.parse(videoStartedAt);
  if (Number.isNaN(t0)) return '';
  const cues = beats.map((step, index) => {
    const start = Math.max(0, Date.parse(step.startedAt) - t0);
    const next = beats[index + 1];
    const rawEnd = next ? Date.parse(next.startedAt) - t0 : start + (step.durationMs ?? 1000);
    const end = Math.max(start + 1, Number.isFinite(rawEnd) ? rawEnd : start + 1000);
    return `${index + 1}\n${timestamp(start)} --> ${timestamp(end)}\n${escapeText(step.label)}\n`;
  });
  return `WEBVTT\n\n${cues.join('\n')}`;
}
```

**Step 4: Verify it passes**

Run: `node --test tests/subtitle-helpers.test.mjs`
Expected: 2 tests pass.

**Step 5: Commit**

```bash
git add scripts/subtitles.mjs tests/subtitle-helpers.test.mjs
git commit -m "test: generate WebVTT cues from e2e step timings"
```

---

### Task 2: Allure result mapper with unit test

**Files:**
- Create: `scripts/allure-result.mjs`
- Create: `tests/allure-result.test.mjs`

**Step 1: Write the failing test**

```js
import assert from 'node:assert/strict';
import test from 'node:test';
import { mapAllureStatus, toAllureResult } from '../scripts/allure-result.mjs';

test('mapAllureStatus maps e2e statuses to Allure statuses', () => {
  assert.equal(mapAllureStatus('passed'), 'passed');
  assert.equal(mapAllureStatus('failed'), 'failed');
  assert.equal(mapAllureStatus('timed-out'), 'broken');
  assert.equal(mapAllureStatus('interrupted'), 'broken');
  assert.equal(mapAllureStatus('skipped'), 'skipped');
});

test('toAllureResult maps a finished e2e result with steps and attachments', () => {
  const result = {
    id: 'run:0',
    status: 'passed',
    title: 'todo CRUD journey',
    file: 'tests/todo-journey.e2e.ts',
    titlePath: ['todo CRUD journey'],
    tags: ['journey'],
    attempts: [{
      status: 'passed',
      startedAt: '2026-12-20T02:00:00.000Z',
      durationMs: 5000,
      steps: [
        { api: 'app.open', label: '/docs', startedAt: '2026-12-20T02:00:00.100Z', durationMs: 50, status: 'passed' },
        { api: 'test.step', label: 'Create a todo', startedAt: '2026-12-20T02:00:01.000Z', durationMs: 2000, status: 'passed' },
      ],
    }],
  };
  const allure = toAllureResult(result, {
    attachments: [{ name: 'journey video', type: 'video/webm', source: 'run-0-video.webm' }],
    redact: (text) => text,
  });
  assert.equal(allure.status, 'passed');
  assert.equal(allure.steps.length, 1);
  assert.equal(allure.steps[0].name, 'Create a todo');
  assert.equal(allure.attachments[0].source, 'run-0-video.webm');
  assert.ok(allure.start < allure.stop);
  assert.ok(allure.labels.some((label) => label.name === 'tag' && label.value === 'journey'));
});
```

**Step 2: Run it and verify it fails**

Run: `node --test tests/allure-result.test.mjs`
Expected: FAIL with "Cannot find module '../scripts/allure-result.mjs'".

**Step 3: Implement the mapper**

```js
export function mapAllureStatus(status) {
  if (status === 'passed') return 'passed';
  if (status === 'failed') return 'failed';
  if (status === 'skipped') return 'skipped';
  return 'broken';
}

function safeId(id) {
  return String(id ?? 'result').replace(/[^a-zA-Z0-9_-]/g, '-');
}

export function toAllureResult(result, { attachments = [], redact = (text) => text } = {}) {
  const attempt = result?.attempts?.at(-1) ?? {};
  const start = Date.parse(attempt.startedAt ?? '') || Date.now();
  const stop = start + (attempt.durationMs ?? 0);
  const steps = (attempt.steps ?? [])
    .filter((step) => step?.api === 'test.step')
    .map((step) => {
      const stepStart = Date.parse(step.startedAt ?? '') || start;
      return {
        name: redact(String(step.label ?? 'step')),
        status: mapAllureStatus(step.status),
        stage: 'finished',
        start: stepStart,
        stop: stepStart + (step.durationMs ?? 0),
      };
    });
  const titlePath = result?.titlePath ?? [];
  const fullName = [result?.file, ...titlePath].filter(Boolean).join(' > ');
  return {
    uuid: safeId(result?.id),
    historyId: safeId(fullName),
    name: redact(String(result?.title ?? 'test')),
    fullName: redact(fullName),
    status: mapAllureStatus(result?.status ?? attempt.status),
    stage: 'finished',
    start,
    stop,
    labels: [
      { name: 'epic', value: 'CrewAI SDLC POC' },
      { name: 'feature', value: 'Todo API' },
      { name: 'suite', value: redact(String(result?.file ?? 'tests')) },
      { name: 'framework', value: 'e2e' },
      { name: 'language', value: 'typescript' },
      ...(result?.tags ?? []).map((tag) => ({ name: 'tag', value: redact(String(tag)) })),
    ],
    steps,
    attachments,
    description: redact(`Recorded journey: ${fullName}`),
  };
}
```

**Step 4: Verify it passes**

Run: `node --test tests/allure-result.test.mjs`
Expected: 2 tests pass.

**Step 5: Commit**

```bash
git add scripts/allure-result.mjs tests/allure-result.test.mjs
git commit -m "test: map e2e results to Allure results"
```

---

### Task 3: Custom Allure reporter that writes VTT and attachments

**Files:**
- Create: `scripts/allure-reporter.mjs`
- Create: `tests/allure-reporter.test.mjs`

**Step 1: Write the failing test**

```js
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import test from 'node:test';
import { allureReporter } from '../scripts/allure-reporter.mjs';

test('allureReporter writes VTT, copied video, and one Allure result', async () => {
  const root = await fs.mkdtemp(path.join(os.tmpdir(), 'allure-reporter-'));
  const artifactsRoot = path.join(root, '.e2e');
  const videoPath = path.join(artifactsRoot, 'results', 'attempt-1', 'video', 'video.webm');
  await fs.mkdir(path.dirname(videoPath), { recursive: true });
  await fs.writeFile(videoPath, 'fake-webm');
  const run = {
    projectRoot: root,
    artifactsRoot,
    outputDir: artifactsRoot,
    redact: (text) => text,
    report: {
      run: {
        results: [{
          id: 'run:0',
          status: 'passed',
          title: 'todo CRUD journey',
          file: 'tests/todo-journey.e2e.ts',
          titlePath: ['todo CRUD journey'],
          tags: ['journey'],
          attempts: [{
            status: 'passed',
            startedAt: '2026-12-20T02:00:00.000Z',
            durationMs: 5000,
            steps: [{ api: 'test.step', label: 'Create a todo', startedAt: '2026-12-20T02:00:01.000Z', durationMs: 2000, status: 'passed' }],
            artifacts: [{ kind: 'video', path: 'results/attempt-1/video/video.webm', startedAt: '2026-12-20T02:00:00.000Z', mediaType: 'video/webm' }],
          }],
        }],
      },
    },
  };

  const summary = await allureReporter.onRunFinished(run, new AbortController().signal);
  assert.ok(summary?.length);
  const resultsDir = path.join(root, 'allure-results');
  const files = await fs.readdir(resultsDir);
  assert.equal(files.filter((file) => file.endsWith('-result.json')).length, 1);
  assert.ok(files.some((file) => file.endsWith('-subtitles.vtt')));
  assert.ok(files.some((file) => file.endsWith('-video.webm')));
  const resultFile = files.find((file) => file.endsWith('-result.json'));
  const allure = JSON.parse(await fs.readFile(path.join(resultsDir, resultFile), 'utf8'));
  assert.equal(allure.steps[0].name, 'Create a todo');
  await fs.rm(root, { recursive: true, force: true });
});
```

**Step 2: Run it and verify it fails**

Run: `node --test tests/allure-reporter.test.mjs`
Expected: FAIL with "Cannot find module '../scripts/allure-reporter.mjs'".

**Step 3: Implement the reporter**

```js
import fs from 'node:fs/promises';
import path from 'node:path';

import { toAllureResult } from './allure-result.mjs';
import { buildVtt } from './subtitles.mjs';

function safeId(id) {
  return String(id ?? 'result').replace(/[^a-zA-Z0-9_-]/g, '-');
}

async function copyFileIfPresent(source, destination) {
  try {
    await fs.copyFile(source, destination);
    return true;
  } catch {
    return false;
  }
}

export const allureReporter = {
  name: 'allure',
  async onRunFinished(run, signal) {
    const resultsDir = path.join(run.projectRoot, 'allure-results');
    await fs.mkdir(resultsDir, { recursive: true });
    const redact = typeof run.redact === 'function' ? run.redact : (text) => text;
    const written = [];

    for (const result of run?.report?.run?.results ?? []) {
      if (signal?.aborted) break;
      const attempt = result?.attempts?.at(-1);
      if (!attempt) continue;
      const id = safeId(result.id);
      const attachments = [];

      const videos = (attempt.artifacts ?? []).filter((artifact) => artifact?.kind === 'video' && artifact.path);
      for (const [index, video] of videos.entries()) {
        const videoName = `${id}-video-${index}.webm`;
        const videoSource = path.join(run.artifactsRoot, video.path);
        if (!(await copyFileIfPresent(videoSource, path.join(resultsDir, videoName)))) continue;
        attachments.push({ name: 'journey video', type: 'video/webm', source: videoName });

        const vtt = buildVtt({ videoStartedAt: video.startedAt, steps: attempt.steps ?? [] });
        if (vtt) {
          const vttName = `${id}-subtitles-${index}.vtt`;
          await fs.writeFile(path.join(resultsDir, vttName), vtt, 'utf8');
          attachments.push({ name: 'subtitles', type: 'text/vtt', source: vttName });
        }
      }

      const screenshots = (attempt.artifacts ?? []).filter((artifact) => artifact?.kind === 'screenshot' && artifact.path);
      for (const [index, screenshot] of screenshots.entries()) {
        const name = `${id}-screenshot-${index}.png`;
        if (await copyFileIfPresent(path.join(run.artifactsRoot, screenshot.path), path.join(resultsDir, name))) {
          attachments.push({ name: 'failure screenshot', type: 'image/png', source: name });
        }
      }

      const allure = toAllureResult(result, { attachments, redact });
      await fs.writeFile(path.join(resultsDir, `${allure.uuid}-result.json`), JSON.stringify(allure, null, 2), 'utf8');
      written.push(allure.uuid);
    }

    return [{ label: 'Allure results', text: `allure-results/ (${written.length})` }];
  },
};
```

**Step 4: Verify it passes**

Run: `node --test tests/allure-reporter.test.mjs`
Expected: 1 test passes.

**Step 5: Commit**

```bash
git add scripts/allure-reporter.mjs tests/allure-reporter.test.mjs
git commit -m "feat: add e2e reporter that writes VTT and Allure results"
```

---

### Task 4: Register reporters, install Allure CLI, add npm scripts

**Files:**
- Modify: `package.json`
- Modify: `e2e.config.ts`

**Step 1: Install packages**

```bash
npm install --save-dev @e2e-dev/html-reporter allure-commandline
```

Expected: added packages, 0 vulnerabilities.

**Step 2: Update config reporters and recording**

In `e2e.config.ts`:
- import `{ htmlReporter }` from `'@e2e-dev/html-reporter'`,
- import `{ allureReporter }` from `'./scripts/allure-reporter.mjs'`,
- add `trace: 'on'`, `video: 'on'`, `workers: 1`,
- set `reporters: ['list', 'junit', 'ctrf', htmlReporter(), allureReporter]`.

Keep the existing target and `opencodeConsole('go/hy4-flash')` model.

**Step 3: Add npm scripts**

In `package.json` scripts add:
```json
"report:allure": "allure generate allure-results --clean -o allure-report",
"verify:journey": "npm run test:e2e && npm run report:allure"
```

**Step 4: Verify config loads**

Run: `npx e2e doctor --check-model`
Expected: node/config/browser/model all pass.

Run: `npx e2e list`
Expected: lists tests without starting the app.

**Step 5: Commit**

```bash
git add package.json package-lock.json e2e.config.ts
git commit -m "feat: register HTML and Allure reporters for e2e"
```

---

### Task 5: Add the recorded Todo CRUD journey test

**Files:**
- Create: `tests/todo-journey.e2e.ts`
- Read first: `.agents/skills/e2e/references/writing-tests.md` (A complete file, Structure, Cases, Review).

**Step 1: Write the journey test**

```ts
import { test } from '@e2e-dev/web';
import { expect } from 'e2e';

const body = (title: string, completed = false) => JSON.stringify({ title, completed });

test('todo CRUD journey in Swagger UI', { tags: ['journey'] }, async ({ app, browser }) => {
  await test.step('Open the API documentation', async () => {
    await app.open('/docs');
  });

  const post = browser.locator('.opblock-post').first();
  await test.step('Create a todo', async () => {
    await post.getByRole('button', 'Try it out').tap();
    await post.locator('textarea').fill(body('journey todo'));
    await post.getByRole('button', 'Execute').tap();
  });

  const list = browser.locator('.opblock-get').filter({ hasText: '/todos' }).first();
  await test.step('List todos', async () => {
    await list.getByRole('button', 'Try it out').tap();
    await list.getByRole('button', 'Execute').tap();
  });

  const getItem = browser.locator('.opblock-get').filter({ hasText: '/todos/{todo_id}' }).first();
  await test.step('Read the created todo', async () => {
    await getItem.getByRole('button', 'Try it out').tap();
    await getItem.getByLabel('todo_id').fill('1');
    await getItem.getByRole('button', 'Execute').tap();
  });

  const put = browser.locator('.opblock-put').first();
  await test.step('Update the todo', async () => {
    await put.getByRole('button', 'Try it out').tap();
    await put.getByLabel('todo_id').fill('1');
    await put.locator('textarea').fill(body('journey todo updated', true));
    await put.getByRole('button', 'Execute').tap();
  });

  const del = browser.locator('.opblock-delete').first();
  await test.step('Delete the todo', async () => {
    await del.getByRole('button', 'Try it out').tap();
    await del.getByLabel('todo_id').fill('1');
    await del.getByRole('button', 'Execute').tap();
  });

  // Every assertion is at the end; the steps above are the recorded beats.
  await expect(browser.locator('.swagger-ui')).toBeVisible();
  await expect(post.locator('.response-col_status').first()).toContainText('201');
});
```

If a selector does not match, open `.e2e/results/todo-journey-*/attempt-1/trace.md` after the red run and adjust only the selector; do not remove `test.step` beats or move assertions mid-test.

**Step 2: Run the test with video**

Run: `npx e2e run tests/todo-journey.e2e.ts --video on --action-timeout 5000 --retries 0`
Expected: PASS after selector iteration.

**Step 3: Run it alone twice**

Run the same command twice. Expected: PASS both times (no shared state between tests).

**Step 4: Drop the debugging flags and verify full journey**

Run: `npm run test:e2e`
Expected: PASS; `.e2e/results/.../video/video.webm` exists.

**Step 5: Commit**

```bash
git add tests/todo-journey.e2e.ts
git commit -m "test: record Todo CRUD journey in Swagger UI"
```

---

### Task 6: Generate and verify Allure report, document workflow

**Files:**
- Modify: `README.md`
- Modify: `.gitignore` (only if Allure outputs are not already ignored)

**Step 1: Generate the report**

Run: `npm run report:allure`
Expected: `allure-report/index.html` exists.

Inspect:
- `allure-results/*-result.json` — one result, step names equal the six `test.step` labels.
- matching `*-subtitles-0.vtt` — six cues, timings ascending.
- `allure-results/*-video-0.webm` — non-empty.

**Step 2: Add README section**

```markdown
## Recorded journey, subtitles, and Allure report

```bash
npm run test:e2e        # records Todo CRUD journey with video and step captions
npm run report:allure   # writes allure-report/index.html
npm run verify:journey  # both commands in order
```

The e2e reporter writes WebVTT from `test.step` timings next to the video and emits Allure
results with the same step names. Open `allure-report/index.html` locally. Upload
`.e2e/results/`, `allure-results/`, and `allure-report/` together in CI and gate the job on
the e2e exit code. Videos mask nothing; keep secrets out of the journey.
```

**Step 3: Verify no secret leakage**

Search generated VTT, Allure JSON, and README for API key values. Expected: none.

**Step 4: Commit**

```bash
git add README.md .gitignore
git commit -m "docs: document recorded journey, subtitles, and Allure workflow"
```

---

### Completion checklist

- [ ] `node --test tests/subtitle-helpers.test.mjs tests/allure-result.test.mjs tests/allure-reporter.test.mjs` passes.
- [ ] `npm run test:e2e` passes and produces WebM + VTT.
- [ ] `npm run report:allure` produces `allure-report/index.html`.
- [ ] Allure result has steps matching `test.step` labels and video/VTT attachments.
- [ ] No credentials in generated artifacts or docs.
