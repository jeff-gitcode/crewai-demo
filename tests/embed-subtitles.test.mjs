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
