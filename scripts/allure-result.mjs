export function mapAllureStatus(status) {
  if (status === 'passed') return 'passed';
  if (status === 'failed') return 'failed';
  if (status === 'skipped') return 'skipped';
  return 'broken';
}

function safeId(id) {
  return String(id ?? 'result').replace(/[^a-zA-Z0-9_-]/g, '-');
}

export function toAllureResult(result, { attachments = [], redact = (text) => text } = {}) {
  const attempt = result?.attempts?.at(-1) ?? {};
  const start = Date.parse(attempt.startedAt ?? '') || Date.now();
  const stop = start + (attempt.durationMs ?? 0);
  const steps = (attempt.steps ?? [])
    .filter((step) => step?.api === 'test.step')
    .map((step) => {
      const stepStart = Date.parse(step.startedAt ?? '') || start;
      return {
        name: redact(String(step.label ?? 'step')),
        status: mapAllureStatus(step.status),
        stage: 'finished',
        start: stepStart,
        stop: stepStart + (step.durationMs ?? 0),
      };
    });
  const titlePath = result?.titlePath ?? [];
  const fullName = titlePath.length > 0
    ? [result?.file, ...titlePath].filter(Boolean).join(' > ')
    : [result?.file, result?.title].filter(Boolean).join(' > ');
  return {
    uuid: safeId(result?.id),
    historyId: safeId(fullName),
    name: redact(String(titlePath.at(-1) ?? result?.title ?? 'test')),
    fullName: redact(fullName),
    status: mapAllureStatus(result?.status ?? attempt.status),
    stage: 'finished',
    start,
    stop,
    labels: [
      { name: 'epic', value: 'CrewAI SDLC POC' },
      { name: 'feature', value: 'Todo API' },
      { name: 'suite', value: redact(String(result?.file ?? 'tests')) },
      { name: 'framework', value: 'e2e' },
      { name: 'language', value: 'typescript' },
      ...(result?.tags ?? []).map((tag) => ({ name: 'tag', value: redact(String(tag)) })),
    ],
    steps,
    attachments,
    description: redact(`Recorded journey: ${fullName}`),
  };
}
