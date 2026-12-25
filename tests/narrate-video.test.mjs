import assert from 'node:assert/strict';
import test from 'node:test';
import { buildAss, buildNarratedFfmpegArgs, parseVtt } from '../scripts/narrate-video.mjs';

test('parseVtt reads cue timings and multi-line text', () => {
  const vtt =
    'WEBVTT\n\n1\n00:00:00.002 --> 00:01:09.166\nStart the CrewAI workflow\n\n' +
    '2\n00:01:09.166 --> 00:01:14.107\nApprove\narchitecture\n';
  assert.deepEqual(parseVtt(vtt), [
    { startMs: 2, endMs: 69166, text: 'Start the CrewAI workflow' },
    { startMs: 69166, endMs: 74107, text: 'Approve architecture' },
  ]);
});

test('buildAss emits styled dialogue lines in centisecond timing', () => {
  const ass = buildAss({
    cues: [
      { startMs: 0, endMs: 69166, text: 'Start the CrewAI workflow' },
      { startMs: 69166, endMs: 74107, text: 'Approve {architecture}' },
    ],
  });
  assert.match(ass, /\[V4\+ Styles\]/);
  assert.match(ass, /Style: Default,Segoe UI,28,/);
  assert.match(ass, /Dialogue: 0,0:00:00\.00,0:01:09\.17,Default,,0,0,0,,Start the CrewAI workflow/);
  assert.match(ass, /Approve \\\{architecture\\\}/);
});

test('buildNarratedFfmpegArgs burns subtitles and delays each cue audio', () => {
  const args = buildNarratedFfmpegArgs({
    videoPath: 'in/video.webm',
    assName: 'narration.ass',
    wavNames: ['cue-01.wav', 'cue-02.wav'],
    cues: [
      { startMs: 0, endMs: 1000, text: 'One' },
      { startMs: 69166, endMs: 74107, text: 'Two' },
    ],
    outputPath: 'out/narrated.mp4',
  });
  const filter = args[args.indexOf('-filter_complex') + 1];
  assert.match(filter, /\[0:v\]ass=filename=narration\.ass\[v\]/);
  assert.match(filter, /\[1:a\]adelay=delays=0:all=1\[a0\]/);
  assert.match(filter, /\[2:a\]adelay=delays=69166:all=1\[a1\]/);
  assert.match(filter, /\[a0\]\[a1\]amix=inputs=2:duration=longest:normalize=0\[a\]/);
  assert.ok(args.includes('libx264'));
  assert.ok(args.includes('aac'));
  assert.equal(args.at(-1), 'out/narrated.mp4');
});
