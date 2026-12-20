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
        const videoName = videos.length > 1 ? `${id}-video-${index}.webm` : `${id}-video.webm`;
        const videoSource = path.join(run.artifactsRoot, video.path);
        if (!(await copyFileIfPresent(videoSource, path.join(resultsDir, videoName)))) continue;
        attachments.push({ name: 'journey video', type: 'video/webm', source: videoName });

        const vtt = buildVtt({ videoStartedAt: video.startedAt, steps: attempt.steps ?? [] });
        if (vtt) {
          const vttName = videos.length > 1 ? `${id}-subtitles-${index}.vtt` : `${id}-subtitles.vtt`;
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
