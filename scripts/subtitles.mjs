function timestamp(ms) {
  const total = Math.max(0, Math.round(ms));
  const hours = Math.floor(total / 3600000);
  const minutes = Math.floor((total % 3600000) / 60000);
  const seconds = Math.floor((total % 60000) / 1000);
  const millis = total % 1000;
  return `${String(hours).padStart(2, '0')}:${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}.${String(millis).padStart(3, '0')}`;
}

function escapeText(text) {
  return String(text ?? '').replaceAll('-->', '--&gt;').replace(/\r\n|\r|\n/g, ' ');
}

export function buildVtt({ videoStartedAt, steps }) {
  if (!videoStartedAt) return '';
  const t0 = Date.parse(videoStartedAt);
  if (Number.isNaN(t0)) return '';
  const beats = (steps ?? [])
    .filter(
      (step) => step?.api === 'test.step' && step.startedAt && !Number.isNaN(Date.parse(step.startedAt)),
    )
    // A span recording (app.startRecording) starts after earlier test steps ended.
    // Keep only steps whose interval overlaps the recording; a step still running
    // when recording starts stays in, clipped to the recording's start.
    .filter((step) => {
      const duration = Number.isFinite(step.durationMs) ? Math.max(0, step.durationMs) : 0;
      return Date.parse(step.startedAt) + duration > t0;
    });
  if (beats.length === 0) return '';
  const cues = beats.map((step, index) => {
    const stepStart = Date.parse(step.startedAt);
    const start = Math.max(0, stepStart - t0);
    const next = beats[index + 1];
    const duration = Number.isFinite(step.durationMs) ? Math.max(0, step.durationMs) : 0;
    const ownEnd = stepStart < t0 ? Math.max(start + 1, stepStart + duration - t0) : start + Math.max(duration, 1);
    const rawEnd = next ? Date.parse(next.startedAt) - t0 : ownEnd;
    const end = Math.max(start + 1, rawEnd);
    return `${index + 1}\n${timestamp(start)} --> ${timestamp(end)}\n${escapeText(step.label)}\n`;
  });
  return `WEBVTT\n\n${cues.join('\n')}`;
}
