import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import test from 'node:test';
import { allureReporter } from '../scripts/allure-reporter.mjs';

test('allureReporter writes VTT, copied video, and one Allure result', async (t) => {
  const root = await fs.mkdtemp(path.join(os.tmpdir(), 'allure-reporter-'));
  const artifactsRoot = path.join(root, '.e2e');
  const videoPath = path.join(artifactsRoot, 'results', 'attempt-1', 'video', 'video.webm');
  await fs.mkdir(path.dirname(videoPath), { recursive: true });
  await fs.writeFile(videoPath, 'fake-webm');
  // Stub the ffmpeg process so no real transcoding happens. The stub writes a
  // non-empty file at the last ffmpeg argument (the output path) and succeeds.
  const originalSpawn = allureReporter.spawn;
  const originalNarrate = allureReporter.narrate;
  allureReporter.spawn = async (_cmd, args) => {
    await fs.writeFile(args.at(-1), 'fake-mp4');
    return 0;
  };
  allureReporter.narrate = async () => false;
  t.after(() => {
    allureReporter.spawn = originalSpawn;
    allureReporter.narrate = originalNarrate;
  });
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
  assert.deepEqual(allure.attachments, [
    { name: 'journey video', type: 'video/webm', source: 'run-0-video.webm' },
    { name: 'subtitles', type: 'text/vtt', source: 'run-0-subtitles.vtt' },
    { name: 'journey video with subtitles', type: 'video/mp4', source: 'run-0-captioned.mp4' },
  ]);
  for (const attachment of allure.attachments) {
    assert.ok(files.includes(attachment.source), `missing attachment file: ${attachment.source}`);
  }
  // The captioned MP4 is added when a stub ffmpeg succeeds.
  assert.ok(files.some((file) => file.endsWith('-captioned.mp4')));
  assert.ok(allure.attachments.some((a) => a.type === 'video/mp4'));
  await fs.rm(root, { recursive: true, force: true });
});

test('allureReporter omits video and VTT attachments when the video artifact is missing', async () => {
  const root = await fs.mkdtemp(path.join(os.tmpdir(), 'allure-reporter-missing-'));
  const artifactsRoot = path.join(root, '.e2e');
  await fs.mkdir(artifactsRoot, { recursive: true });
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
            artifacts: [{ kind: 'video', path: 'results/attempt-1/video/missing.webm', startedAt: '2026-12-20T02:00:00.000Z', mediaType: 'video/webm' }],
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
  assert.ok(!files.some((file) => file.endsWith('.webm') || file.endsWith('.vtt')));
  const resultFile = files.find((file) => file.endsWith('-result.json'));
  const allure = JSON.parse(await fs.readFile(path.join(resultsDir, resultFile), 'utf8'));
  assert.deepEqual(allure.attachments, []);
  for (const attachment of allure.attachments) {
    assert.ok(files.includes(attachment.source), `missing attachment file: ${attachment.source}`);
  }
  await fs.rm(root, { recursive: true, force: true });
});

test('allureReporter skips the captioned MP4 when ffmpeg fails', async (t) => {
  const root = await fs.mkdtemp(path.join(os.tmpdir(), 'allure-reporter-mux-fail-'));
  const artifactsRoot = path.join(root, '.e2e');
  const videoPath = path.join(artifactsRoot, 'results', 'attempt-1', 'video', 'video.webm');
  await fs.mkdir(path.dirname(videoPath), { recursive: true });
  await fs.writeFile(videoPath, 'fake-webm');
  const originalSpawn = allureReporter.spawn;
  allureReporter.spawn = async () => 1;
  t.after(() => { allureReporter.spawn = originalSpawn; });
  t.after(async () => fs.rm(root, { recursive: true, force: true }));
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
  assert.ok(!files.some((file) => file.endsWith('.mp4')));
  const resultFile = files.find((file) => file.endsWith('-result.json'));
  const allure = JSON.parse(await fs.readFile(path.join(resultsDir, resultFile), 'utf8'));
  assert.deepEqual(allure.attachments, [
    { name: 'journey video', type: 'video/webm', source: 'run-0-video.webm' },
    { name: 'subtitles', type: 'text/vtt', source: 'run-0-subtitles.vtt' },
  ]);
});

test('allureReporter attaches the narrated MP4 when narration succeeds', async (t) => {
  const root = await fs.mkdtemp(path.join(os.tmpdir(), 'allure-reporter-narrated-'));
  const artifactsRoot = path.join(root, '.e2e');
  const videoPath = path.join(artifactsRoot, 'results', 'attempt-1', 'video', 'video.webm');
  await fs.mkdir(path.dirname(videoPath), { recursive: true });
  await fs.writeFile(videoPath, 'fake-webm');
  const originalSpawn = allureReporter.spawn;
  const originalNarrate = allureReporter.narrate;
  allureReporter.spawn = async (_cmd, args) => {
    await fs.writeFile(args.at(-1), 'fake-mp4');
    return 0;
  };
  allureReporter.narrate = async ({ outputPath }) => {
    await fs.writeFile(outputPath, 'fake-narrated');
    return true;
  };
  t.after(() => {
    allureReporter.spawn = originalSpawn;
    allureReporter.narrate = originalNarrate;
  });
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

  await allureReporter.onRunFinished(run, new AbortController().signal);
  const resultsDir = path.join(root, 'allure-results');
  const files = await fs.readdir(resultsDir);
  assert.ok(files.includes('run-0-narrated.mp4'));
  const resultFile = files.find((file) => file.endsWith('-result.json'));
  const allure = JSON.parse(await fs.readFile(path.join(resultsDir, resultFile), 'utf8'));
  assert.ok(allure.attachments.some((a) => a.name === 'journey video with subtitles and voice' && a.source === 'run-0-narrated.mp4'));
  await fs.rm(root, { recursive: true, force: true });
});
