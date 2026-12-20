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
