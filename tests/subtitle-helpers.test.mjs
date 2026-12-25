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

test('buildVtt skips steps with an invalid startedAt', () => {
  const vtt = buildVtt({
    videoStartedAt: '2026-12-20T02:00:00.000Z',
    steps: [
      { api: 'test.step', label: 'Broken time', startedAt: 'not-a-date', durationMs: 500 },
      { api: 'test.step', label: 'Valid step', startedAt: '2026-12-20T02:00:01.000Z', durationMs: 500 },
    ],
  });
  assert.doesNotMatch(vtt, /NaN/);
  assert.doesNotMatch(vtt, /Broken time/);
  assert.match(vtt, /Valid step/);
  assert.equal((vtt.match(/--> /g) ?? []).length, 1);
});

test('buildVtt flattens a multi-line label to one line', () => {
  const vtt = buildVtt({
    videoStartedAt: '2026-12-20T02:00:00.000Z',
    steps: [
      { api: 'test.step', label: 'First line\r\nSecond\nline', startedAt: '2026-12-20T02:00:00.000Z', durationMs: 500 },
      { api: 'test.step', label: 'Next cue', startedAt: '2026-12-20T02:00:01.000Z', durationMs: 500 },
    ],
  });
  assert.match(vtt, /First line Second line\n/);
  assert.doesNotMatch(vtt, /First line\r?\n/);
  assert.match(vtt, /2\n00:00:01\.000 --> 00:00:01\.500\nNext cue/);
});

test('buildVtt drops steps before a late span recording and clips an in-flight step to zero', () => {
  const vtt = buildVtt({
    videoStartedAt: '2026-12-20T02:00:10.000Z',
    steps: [
      { api: 'test.step', label: 'Start the workflow', startedAt: '2026-12-20T02:00:00.000Z', durationMs: 5000 },
      { api: 'test.step', label: 'Approve architecture', startedAt: '2026-12-20T02:00:05.000Z', durationMs: 1000 },
      { api: 'test.step', label: 'Use the generated Todo API', startedAt: '2026-12-20T02:00:08.000Z', durationMs: 10000 },
      { api: 'test.step', label: 'Inspect the response', startedAt: '2026-12-20T02:00:12.000Z', durationMs: 2000 },
    ],
  });
  assert.doesNotMatch(vtt, /Start the workflow|Approve architecture/);
  assert.match(vtt, /1\n00:00:00\.000 --> 00:00:02\.000\nUse the generated Todo API/);
  assert.match(vtt, /2\n00:00:02\.000 --> 00:00:04\.000\nInspect the response/);
  assert.equal((vtt.match(/--> /g) ?? []).length, 2);
});
