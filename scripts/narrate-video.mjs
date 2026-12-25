import { spawn as nodeSpawn } from 'node:child_process';
import { existsSync } from 'node:fs';
import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';

const DEFAULT_VOICE = 'Microsoft Zira Desktop';

function timestampToMs(value) {
  const match = /^(?:(\d+):)?(\d{1,2}):(\d{2})\.(\d{1,3})$/.exec(value.trim());
  if (!match) return NaN;
  const [, hours = '0', minutes, seconds, fraction] = match;
  return (
    Number(hours) * 3_600_000 +
    Number(minutes) * 60_000 +
    Number(seconds) * 1000 +
    Number(fraction.padEnd(3, '0'))
  );
}

function msToAssTime(ms) {
  const totalCs = Math.max(0, Math.round(ms / 10));
  const cs = totalCs % 100;
  const totalSeconds = Math.floor(totalCs / 100);
  const seconds = totalSeconds % 60;
  const totalMinutes = Math.floor(totalSeconds / 60);
  const minutes = totalMinutes % 60;
  const hours = Math.floor(totalMinutes / 60);
  return `${hours}:${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}.${String(cs).padStart(2, '0')}`;
}

function escapeAssText(text) {
  return String(text ?? '')
    .replaceAll('\r\n', '\n')
    .replaceAll('\r', '\n')
    .replaceAll('\\', '\\\\')
    .replaceAll('{', '\\{')
    .replaceAll('}', '\\}')
    .replaceAll('\n', '\\N');
}

export function parseVtt(vttText) {
  const cues = [];
  const lines = String(vttText ?? '').replace(/^\uFEFF/, '').split(/\r?\n/);
  for (let i = 0; i < lines.length; i += 1) {
    const line = lines[i].trim();
    if (!line.includes('-->')) continue;
    const [startRaw, endWithSettings] = line.split('-->');
    const endRaw = (endWithSettings ?? '').trim().split(/\s+/)[0];
    const startMs = timestampToMs(startRaw);
    const endMs = timestampToMs(endRaw);
    if (!Number.isFinite(startMs) || !Number.isFinite(endMs) || endMs <= startMs) continue;
    const textLines = [];
    let j = i + 1;
    while (j < lines.length && lines[j].trim() !== '') {
      textLines.push(lines[j].trim());
      j += 1;
    }
    const text = textLines.join(' ').replace(/\s+/g, ' ').trim();
    if (text) cues.push({ startMs, endMs, text });
    i = j - 1;
  }
  return cues;
}

export function buildAss({ cues, width = 1280, height = 720 }) {
  const events = cues.map(
    (cue) =>
      `Dialogue: 0,${msToAssTime(cue.startMs)},${msToAssTime(cue.endMs)},Default,,0,0,0,,${escapeAssText(cue.text)}`,
  );
  return [
    '[Script Info]',
    'ScriptType: v4.00+',
    `PlayResX: ${width}`,
    `PlayResY: ${height}`,
    'WrapStyle: 2',
    'ScaledBorderAndShadow: yes',
    '',
    '[V4+ Styles]',
    'Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding',
    'Style: Default,Segoe UI,28,&H00FFFFFF,&H00FFFFFF,&H00141414,&H80000000,-1,0,0,0,100,100,0,0,1,2,1,2,40,40,32,1',
    '',
    '[Events]',
    'Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text',
    ...events,
    '',
  ].join('\n');
}

export function buildNarratedFfmpegArgs({ videoPath, assName, wavNames, cues, outputPath }) {
  const audioLabels = cues.map((cue, index) => {
    const label = `a${index}`;
    const delay = Math.max(0, Math.round(cue.startMs));
    return {
      filter: `[${index + 1}:a]adelay=delays=${delay}:all=1[${label}]`,
      label,
    };
  });
  const audioInputs = audioLabels.map((entry) => `[${entry.label}]`).join('');
  const audioMix =
    audioLabels.length === 1
      ? `[a0]anull[a]`
      : `${audioInputs}amix=inputs=${audioLabels.length}:duration=longest:normalize=0[a]`;
  const filterComplex = [
    `[0:v]ass=filename=${assName}[v]`,
    ...audioLabels.map((entry) => entry.filter),
    audioMix,
  ].join(';');
  return [
    '-y',
    '-i',
    videoPath,
    ...wavNames.flatMap((wav) => ['-i', wav]),
    '-filter_complex',
    filterComplex,
    '-map',
    '[v]',
    '-map',
    '[a]',
    '-c:v',
    'libx264',
    '-preset',
    'veryfast',
    '-crf',
    '23',
    '-pix_fmt',
    'yuv420p',
    '-c:a',
    'aac',
    '-b:a',
    '128k',
    '-movflags',
    '+faststart',
    outputPath,
  ];
}

function runProcess(command, args, options) {
  const { promise, resolve } = Promise.withResolvers();
  const child = nodeSpawn(command, args, options);
  let settled = false;
  const finish = (code) => {
    if (settled) return;
    settled = true;
    resolve(code);
  };
  child.on('error', () => finish(1));
  child.on('exit', (code) => finish(code ?? 1));
  if (options?.timeout) {
    const timer = setTimeout(() => {
      child.kill();
      finish(124);
    }, options.timeout);
    child.on('exit', () => clearTimeout(timer));
  }
  return promise;
}

const POWERSHELL_TTS = [
  'Add-Type -AssemblyName System.Speech',
  '$s = New-Object System.Speech.Synthesis.SpeechSynthesizer',
  'if ($env:NARRATION_VOICE) { try { $s.SelectVoice($env:NARRATION_VOICE) } catch {} }',
  '$s.Rate = 0',
  '$s.SetOutputToWaveFile($env:NARRATION_WAV)',
  '$s.Speak($env:NARRATION_TEXT)',
  '$s.Dispose()',
].join('; ');

async function synthesizeCue({ text, wavPath, voice, spawn, timeoutMs }) {
  const env = {
    ...process.env,
    NARRATION_TEXT: text,
    NARRATION_WAV: wavPath,
    NARRATION_VOICE: voice || DEFAULT_VOICE,
  };
  const args = ['-NoProfile', '-NonInteractive', '-Command', POWERSHELL_TTS];
  const code = await spawn('powershell.exe', args, {
    env,
    stdio: 'ignore',
    timeout: timeoutMs,
  });
  if (code !== 0 || !existsSync(wavPath)) return false;
  const info = await fs.stat(wavPath);
  return info.size > 0;
}

export async function narrateVideo({
  ffmpegPath,
  videoPath,
  vttPath,
  outputPath,
  voice = DEFAULT_VOICE,
  spawn,
  platform = process.platform,
  timeoutMs = 600_000,
}) {
  if (!ffmpegPath || !videoPath || !vttPath || !outputPath) return false;
  if (platform !== 'win32' && !spawn) return false;
  const run = spawn ?? runProcess;
  let tempDir;
  try {
    const cues = parseVtt(await fs.readFile(vttPath, 'utf8'));
    if (cues.length === 0) return false;
    tempDir = await fs.mkdtemp(path.join(os.tmpdir(), 'e2e-narrate-'));
    const wavNames = [];
    for (const [index, cue] of cues.entries()) {
      const wavName = `cue-${String(index + 1).padStart(2, '0')}.wav`;
      const wavPath = path.join(tempDir, wavName);
      const ok = await synthesizeCue({ text: cue.text, wavPath, voice, spawn: run, timeoutMs: 60_000 });
      if (!ok) return false;
      wavNames.push(wavName);
    }
    const assName = 'narration.ass';
    await fs.writeFile(path.join(tempDir, assName), buildAss({ cues }), 'utf8');
    const args = buildNarratedFfmpegArgs({
      videoPath: path.resolve(videoPath),
      assName,
      wavNames,
      cues,
      outputPath: path.resolve(outputPath),
    });
    const code = await run(ffmpegPath, args, {
      cwd: tempDir,
      stdio: 'ignore',
      timeout: timeoutMs,
    });
    if (code !== 0 || !existsSync(outputPath)) return false;
    const info = await fs.stat(outputPath);
    return info.size > 0;
  } catch {
    return false;
  } finally {
    if (tempDir) await fs.rm(tempDir, { recursive: true, force: true }).catch(() => undefined);
  }
}
