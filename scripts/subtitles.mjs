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
  const beats = (steps ?? []).filter(
    (step) => step?.api === 'test.step' && step.startedAt && !Number.isNaN(Date.parse(step.startedAt)),
  );
  if (!videoStartedAt || beats.length === 0) return '';
  const t0 = Date.parse(videoStartedAt);
  if (Number.isNaN(t0)) return '';
  const cues = beats.map((step, index) => {
    const start = Math.max(0, Date.parse(step.startedAt) - t0);
    const next = beats[index + 1];
    const rawEnd = next ? Date.parse(next.startedAt) - t0 : start + (step.durationMs ?? 1000);
    const end = Math.max(start + 1, Number.isFinite(rawEnd) ? rawEnd : start + 1000);
    return `${index + 1}\n${timestamp(start)} --> ${timestamp(end)}\n${escapeText(step.label)}\n`;
  });
  return `WEBVTT\n\n${cues.join('\n')}`;
}
