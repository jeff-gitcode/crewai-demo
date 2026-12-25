import fs from 'node:fs/promises';
import path from 'node:path';

import ffmpegPath from 'ffmpeg-static';

import { toAllureResult } from './allure-result.mjs';
import { embedSubtitles } from './embed-subtitles.mjs';
import { narrateVideo } from './narrate-video.mjs';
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
  // Overridable so tests (or embedders) can point at a different ffmpeg binary.
  ffmpegPath,
  // Optional process-runner override, forwarded to embedSubtitles for testing.
  spawn: undefined,
  // Overridable narration builder, forwarded the video and VTT paths.
  narrate: narrateVideo,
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
        const videoName = videos.length > 1 ? `${id}-video-${index}.webm` : `${id}-video.webm`;
        const videoSource = path.join(run.artifactsRoot, video.path);
        if (!(await copyFileIfPresent(videoSource, path.join(resultsDir, videoName)))) continue;
        attachments.push({ name: 'journey video', type: 'video/webm', source: videoName });

        const vtt = buildVtt({ videoStartedAt: video.startedAt, steps: attempt.steps ?? [] });
        if (vtt) {
          const vttName = videos.length > 1 ? `${id}-subtitles-${index}.vtt` : `${id}-subtitles.vtt`;
          await fs.writeFile(path.join(resultsDir, vttName), vtt, 'utf8');
          attachments.push({ name: 'subtitles', type: 'text/vtt', source: vttName });

          const captionedName = videos.length > 1 ? `${id}-captioned-${index}.mp4` : `${id}-captioned.mp4`;
          const captioned = await embedSubtitles({
            ffmpegPath: allureReporter.ffmpegPath ?? ffmpegPath,
            videoPath: videoSource,
            vttPath: path.join(resultsDir, vttName),
            outputPath: path.join(resultsDir, captionedName),
            spawn: allureReporter.spawn,
          });
          if (captioned) {
            attachments.push({ name: 'journey video with subtitles', type: 'video/mp4', source: captionedName });
            const narratedName = videos.length > 1 ? `${id}-narrated-${index}.mp4` : `${id}-narrated.mp4`;
            const narrate = allureReporter.narrate ?? narrateVideo;
            const narrated = await narrate({
              ffmpegPath: allureReporter.ffmpegPath ?? ffmpegPath,
              videoPath: videoSource,
              vttPath: path.join(resultsDir, vttName),
              outputPath: path.join(resultsDir, narratedName),
              spawn: allureReporter.spawn,
            });
            if (narrated) {
              attachments.push({
                name: 'journey video with subtitles and voice',
                type: 'video/mp4',
                source: narratedName,
              });
            }
          }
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
