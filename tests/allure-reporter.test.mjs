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
  assert.deepEqual(allure.attachments, [
    { name: 'journey video', type: 'video/webm', source: 'run-0-video.webm' },
    { name: 'subtitles', type: 'text/vtt', source: 'run-0-subtitles.vtt' },
  ]);
  for (const attachment of allure.attachments) {
    assert.ok(files.includes(attachment.source), `missing attachment file: ${attachment.source}`);
  }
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
