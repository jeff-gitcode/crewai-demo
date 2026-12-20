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

test('toAllureResult derives name from titlePath when title is absent', () => {
  const result = {
    id: 'run:1',
    status: 'passed',
    file: 'tests/todo-journey.e2e.ts',
    titlePath: ['todo CRUD journey'],
    attempts: [{
      status: 'passed',
      startedAt: '2026-12-20T02:00:00.000Z',
      durationMs: 5000,
      steps: [],
    }],
  };
  const allure = toAllureResult(result);
  assert.equal(allure.name, 'todo CRUD journey');
  assert.ok(allure.fullName.includes('todo CRUD journey'));
});
