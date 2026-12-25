/**
 * Read-only live dashboard for the SDLC workflow, used by the live E2E journey
 * video so viewers see real stage progress, approval gates, validation,
 * review, and generated artifacts while the CLI workflow runs.
 */
import { readFile, stat } from 'node:fs/promises';
import { createServer } from 'node:http';
import { readdir } from 'node:fs/promises';
import type { AddressInfo } from 'node:net';
import { join, resolve } from 'node:path';

export type SdlcDashboard = {
  url: string;
  close: () => Promise<void>;
};

const MAX_PREVIEW_CHARS = 6000;

type WorkflowArtifact = {
  key: string;
  path: string;
  size: number;
  mtimeMs: number;
  preview: string;
};

type WorkflowSnapshot = {
  waiting: boolean;
  workflowId?: string;
  stage?: string;
  status?: string;
  approvals?: { requirements?: string; architecture?: string; final?: string };
  implementationStatus?: string;
  retryCount?: number;
  testResults?: {
    passed?: boolean;
    readiness_passed?: boolean;
    tool_failure?: boolean;
    checks?: { name?: string; exit_code?: number; passed?: boolean; timed_out?: boolean }[];
  };
  reviewResult?: { blocking?: boolean; summary?: string; findings?: unknown[] };
  errorDetails?: unknown;
  artifacts?: WorkflowArtifact[];
};

type WorkflowStateFile = {
  workflow_id?: string;
  stage?: string;
  status?: string;
  requirements_approval?: string;
  architecture_approval?: string;
  final_approval?: string;
  implementation_status?: string;
  retry_count?: number;
  test_results?: WorkflowSnapshot['testResults'];
  review_result?: WorkflowSnapshot['reviewResult'];
  error_details?: unknown;
  artifact_paths?: Record<string, string>;
};

async function findWorkflowDir(root: string): Promise<string | undefined> {
  let entries;
  try {
    entries = await readdir(root, { withFileTypes: true });
  } catch {
    return undefined;
  }
  let newest: { directory: string; mtimeMs: number } | undefined;
  for (const entry of entries) {
    if (!entry.isDirectory()) continue;
    const directory = join(root, entry.name);
    try {
      const info = await stat(join(directory, 'workflow.json'));
      if (!newest || info.mtimeMs > newest.mtimeMs) newest = { directory, mtimeMs: info.mtimeMs };
    } catch {
      // Not a workflow directory yet.
    }
  }
  return newest?.directory;
}

async function collectArtifacts(
  directory: string,
  artifactPaths: Record<string, string>,
): Promise<WorkflowArtifact[]> {
  const base = resolve(directory);
  const artifacts: WorkflowArtifact[] = [];
  for (const [key, relativePath] of Object.entries(artifactPaths)) {
    if (typeof relativePath !== 'string') continue;
    const absolute = resolve(base, relativePath);
    if (absolute !== base && !absolute.startsWith(`${base}\\`) && !absolute.startsWith(`${base}/`)) {
      continue;
    }
    try {
      const info = await stat(absolute);
      if (!info.isFile()) continue;
      const text = await readFile(absolute, 'utf8');
      artifacts.push({
        key,
        path: relativePath,
        size: info.size,
        mtimeMs: info.mtimeMs,
        preview: text.slice(0, MAX_PREVIEW_CHARS),
      });
    } catch {
      // Artifact declared in state may not be written yet.
    }
  }
  const byPath = new Map<string, WorkflowArtifact>();
  for (const artifact of artifacts) {
    const existing = byPath.get(artifact.path);
    if (!existing || artifact.mtimeMs > existing.mtimeMs) byPath.set(artifact.path, artifact);
  }
  return [...byPath.values()].sort((a, b) => a.path.localeCompare(b.path));
}

async function snapshot(root: string): Promise<WorkflowSnapshot> {
  const directory = await findWorkflowDir(root);
  if (!directory) return { waiting: true };
  try {
    const state = JSON.parse(await readFile(join(directory, 'workflow.json'), 'utf8')) as WorkflowStateFile;
    return {
      waiting: false,
      workflowId: state.workflow_id,
      stage: state.stage,
      status: state.status,
      approvals: {
        requirements: state.requirements_approval,
        architecture: state.architecture_approval,
        final: state.final_approval,
      },
      implementationStatus: state.implementation_status,
      retryCount: state.retry_count ?? 0,
      testResults: state.test_results,
      reviewResult: state.review_result,
      errorDetails: state.error_details,
      artifacts: await collectArtifacts(directory, state.artifact_paths ?? {}),
    };
  } catch {
    return { waiting: true };
  }
}

const PAGE = `<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>CrewAI SDLC — live workflow</title>
<style>
  * { box-sizing: border-box; }
  body { margin: 0; background: #f3f5fa; color: #182033; font: 13px/1.45 "Segoe UI", system-ui, sans-serif; }
  header { background: #14213d; color: #fff; padding: 12px 22px; display: flex; align-items: center; justify-content: space-between; }
  .brand { display: flex; align-items: baseline; gap: 12px; }
  .brand h1 { margin: 0; font-size: 18px; letter-spacing: .2px; }
  .brand span { color: #a9b9d8; font-size: 12px; }
  .meta { display: flex; align-items: center; gap: 16px; font-size: 12px; color: #d7e1f5; }
  .live { display: inline-flex; align-items: center; gap: 6px; font-weight: 700; color: #7dffa8; }
  .live i { width: 8px; height: 8px; border-radius: 50%; background: #35e37a; display: inline-block; animation: pulse 1s infinite; }
  @keyframes pulse { 0%,100% { opacity: 1; } 50% { opacity: .25; } }
  main { padding: 14px 22px 20px; }
  .pipeline { display: flex; gap: 5px; align-items: stretch; margin-bottom: 12px; }
  .stage { flex: 1; border-radius: 7px; border: 1px solid #d5dceb; background: #fff; padding: 7px 6px; text-align: center; font-size: 11px; line-height: 1.25; color: #5b6781; }
  .stage b { display: block; font-size: 11.5px; color: #33415c; }
  .stage.done { background: #e8f8ee; border-color: #9fdcb6; color: #1f6b40; }
  .stage.done b { color: #17633a; }
  .stage.active { background: #e7f0ff; border-color: #7aa7ee; color: #1d4f9c; box-shadow: 0 0 0 2px rgba(80,130,220,.18); }
  .stage.active b { color: #143e82; }
  .stage.waiting { background: #fff5df; border-color: #e7bd63; color: #865b05; }
  .stage.waiting b { color: #6f4b00; }
  .stage.failed { background: #fdeaea; border-color: #e79a9a; color: #9c2424; }
  .phase { background: #fff; border: 1px solid #d5dceb; border-left: 4px solid #3f6dd3; border-radius: 7px; padding: 9px 13px; margin-bottom: 12px; display: flex; justify-content: space-between; gap: 12px; align-items: center; }
  .phase strong { font-size: 14px; color: #182033; }
  .phase small { color: #667390; font-family: Consolas, monospace; font-size: 11px; white-space: nowrap; }
  .columns { display: grid; grid-template-columns: 430px 1fr; gap: 12px; }
  .panel { background: #fff; border: 1px solid #d5dceb; border-radius: 8px; padding: 10px 12px; margin-bottom: 10px; }
  .panel h2 { margin: 0 0 7px; font-size: 12px; text-transform: uppercase; letter-spacing: .7px; color: #5b6781; }
  .objective { color: #26324a; }
  .row { display: flex; align-items: baseline; gap: 8px; margin: 5px 0; }
  .row .label { width: 112px; flex: none; color: #667390; font-size: 11.5px; }
  .badge { display: inline-block; border-radius: 999px; padding: 1px 9px; font-size: 11px; font-weight: 600; border: 1px solid #cfd7e6; background: #f1f4f9; color: #5d6a84; }
  .badge.ok { background: #e4f7ec; border-color: #9fdcb6; color: #17633a; }
  .badge.warn { background: #fff3d9; border-color: #e7bd63; color: #745000; }
  .badge.bad { background: #fdeaea; border-color: #e79a9a; color: #972020; }
  .checks { margin-top: 4px; }
  .check { display: flex; justify-content: space-between; border-top: 1px dashed #e2e7f0; padding: 3px 0; font-family: Consolas, monospace; font-size: 11.5px; }
  .check:first-child { border-top: 0; }
  .check .ok { color: #17633a; font-weight: 700; }
  .check .bad { color: #972020; font-weight: 700; }
  .review-summary { color: #3a4660; font-size: 12px; max-height: 78px; overflow: hidden; }
  .artifacts-head { display: flex; justify-content: space-between; align-items: baseline; }
  .artifacts-head span { color: #667390; font-family: Consolas, monospace; font-size: 11.5px; }
  .chips { display: flex; flex-wrap: wrap; gap: 5px; margin: 5px 0 8px; }
  .chip { border: 1px solid #d5dceb; background: #f6f8fc; border-radius: 5px; padding: 2px 7px; font-family: Consolas, monospace; font-size: 11px; color: #3d4a66; }
  .chip.selected { border-color: #7aa7ee; background: #e7f0ff; color: #143e82; }
  pre { margin: 0; background: #10182b; color: #d8e3f8; border-radius: 6px; padding: 10px 12px; font: 11.3px/1.42 Consolas, "Cascadia Mono", monospace; max-height: 392px; overflow: hidden; white-space: pre-wrap; word-break: break-word; }
  .empty { color: #6d7a93; font-style: italic; padding: 6px 0; }
  .error { margin-top: 8px; background: #fdeaea; border: 1px solid #e79a9a; border-radius: 6px; padding: 7px 9px; color: #8c1f1f; font-family: Consolas, monospace; font-size: 11px; max-height: 100px; overflow: hidden; white-space: pre-wrap; }
</style>
</head>
<body>
<header>
  <div class="brand"><h1>CrewAI SDLC</h1><span>Live workflow · deterministic Flow + CrewAI agents</span></div>
  <div class="meta"><span id="wf"></span><span id="clock"></span><span class="live"><i></i>LIVE</span></div>
</header>
<main>
  <div class="pipeline" id="pipeline"></div>
  <div class="phase"><strong id="phase">Waiting for workflow start…</strong><small id="statusline"></small></div>
  <div class="columns">
    <div>
      <div class="panel"><h2>Objective</h2><div class="objective" id="objective">—</div></div>
      <div class="panel">
        <h2>Human approval gates</h2>
        <div class="row"><span class="label">Requirements</span><span id="ap-req" class="badge">pending</span></div>
        <div class="row"><span class="label">Architecture gate</span><span id="ap-arch" class="badge">pending</span></div>
        <div class="row"><span class="label">Final gate</span><span id="ap-final" class="badge">pending</span></div>
      </div>
      <div class="panel">
        <h2>Validation &amp; bounded repair</h2>
        <div class="row"><span class="label">Repair attempts</span><span id="retries" class="badge">0 / 3</span></div>
        <div class="checks" id="checks"><span class="empty">Validation has not run yet.</span></div>
        <div class="error" id="error" style="display:none"></div>
      </div>
      <div class="panel">
        <h2>Code review</h2>
        <div class="row"><span class="label">Blocking findings</span><span id="review-state" class="badge">not run</span></div>
        <div class="review-summary" id="review-summary"></div>
      </div>
    </div>
    <div>
      <div class="panel">
        <div class="artifacts-head"><h2>Workflow artifacts</h2><span id="artifact-meta"></span></div>
        <div class="chips" id="chips"></div>
        <pre id="preview">Waiting for the first stage output…</pre>
      </div>
    </div>
  </div>
</main>
<script>
  const PIPELINE = [
    ['requirements', 'Requirements', 'Product Owner'],
    ['architecture', 'Architecture', 'Software Architect'],
    ['arch-gate', 'Gate: architecture', 'human approval'],
    ['implementation', 'Implementation', 'Backend Developer'],
    ['qa', 'QA tests', 'QA Engineer'],
    ['validation', 'Validation', 'compile / lint / test / readiness'],
    ['review', 'Review', 'Code Reviewer'],
    ['final-gate', 'Gate: final', 'human approval'],
    ['completed', 'Completed', 'final state'],
  ];
  const startedAt = Date.now();
  let current = null;
  let selected = null;

  function node(tag, className, text) {
    const element = document.createElement(tag);
    if (className) element.className = className;
    if (text !== undefined) element.textContent = text;
    return element;
  }

  function stageStates(s) {
    const artifacts = s.artifacts || [];
    const paths = artifacts.map(function (a) { return a.path; });
    const hasReq = paths.some(function (p) { return p === 'requirements.md'; });
    const hasDesign = paths.some(function (p) { return p === 'design.md'; });
    const hasTests = paths.some(function (p) { return /(^|\\/)test_[^/]*\\.py$/.test(p); });
    const hasApp = paths.some(function (p) { return /^app\\//.test(p) && /\\.py$/.test(p); });
    const running = s.status === 'running';
    const waitingArch = s.status === 'waiting_architecture_approval';
    const waitingFinal = s.status === 'waiting_final_approval';
    const failed = s.status === 'failed';
    const done = s.status === 'completed';
    const validationDone = s.testResults && s.testResults.passed === true;
    const validationStarted = !!(s.testResults && Array.isArray(s.testResults.checks) && s.testResults.checks.length) || (s.retryCount || 0) > 0;
    const reviewed = !!(s.reviewResult && Object.keys(s.reviewResult).length);
    const states = {};
    states.requirements = hasReq ? 'done' : (running && s.stage === 'requirements' ? 'active' : 'pending');
    states.architecture = hasDesign ? 'done' : (running && s.stage === 'architecture' ? 'active' : (waitingArch ? 'waiting' : 'pending'));
    states['arch-gate'] = s.approvals && s.approvals.architecture === 'approved' ? 'done' : (waitingArch ? 'waiting' : (failed && s.stage === 'architecture' ? 'failed' : 'pending'));
    states.implementation = (s.implementationStatus === 'generated' || hasApp) ? 'done' : (running && s.stage === 'implementation' ? 'active' : 'pending');
    states.qa = hasTests ? 'done' : (running && s.stage === 'qa' ? 'active' : 'pending');
    states.validation = validationDone ? 'done' : ((running && s.stage === 'qa' && hasTests && validationStarted) ? 'active' : (validationStarted ? 'active' : 'pending'));
    states.review = reviewed ? 'done' : (running && s.stage === 'review' ? 'active' : 'pending');
    states['final-gate'] = s.approvals && s.approvals.final === 'approved' ? 'done' : (waitingFinal ? 'waiting' : (failed && s.stage === 'review' && reviewed ? 'failed' : 'pending'));
    states.completed = done ? 'done' : (failed ? 'failed' : 'pending');
    if (failed) {
      for (const key of Object.keys(states)) {
        if (states[key] === 'active') states[key] = 'failed';
      }
    }
    return states;
  }

  function phaseText(s) {
    if (s.waiting || !s.workflowId) return 'Waiting for workflow start…';
    if (s.status === 'completed') return 'Workflow completed — both human gates approved';
    if (s.status === 'failed') {
      const detail = s.errorDetails || {};
      const name = detail.status || detail.stage || 'failed';
      return 'Workflow stopped: ' + name;
    }
    if (s.status === 'waiting_architecture_approval') return 'Paused — waiting for human architecture approval';
    if (s.status === 'waiting_final_approval') return 'Paused — waiting for human final approval';
    if (s.stage === 'requirements') return 'Requirements stage — Product Owner writes requirements + acceptance criteria';
    if (s.stage === 'architecture') return 'Architecture stage — Software Architect designs endpoints + data models';
    if (s.stage === 'implementation') return 'Implementation stage — Backend Developer writes app source files';
    if (s.stage === 'qa') {
      const artifacts = s.artifacts || [];
      const hasTests = artifacts.some(function (a) { return /(^|\\/)test_[^/]*\\.py$/.test(a.path); });
      const started = hasTests || (s.retryCount || 0) > 0 || !!(s.testResults && Array.isArray(s.testResults.checks) && s.testResults.checks.length);
      if (started) return 'Validation stage — compileall, Ruff, pytest, readiness + bounded repair';
      return 'QA stage — QA Engineer writes pytest test files';
    }
    if (s.stage === 'review') return 'Review stage — Code Reviewer checks quality, security, acceptance criteria';
    return 'Stage: ' + (s.stage || '—') + ' (' + (s.status || '—') + ')';
  }

  function badge(element, value) {
    element.textContent = value;
    element.className = 'badge' + (value === 'approved' || value === 'passed' || value === 'clean' ? ' ok' : (value === 'pending' || value === 'pending' ? '' : (value === 'rejected' || value === 'blocked' || value === 'failed' ? ' bad' : ' warn')));
  }

  function renderPipeline(s) {
    const pipeline = document.getElementById('pipeline');
    pipeline.replaceChildren();
    const states = stageStates(s);
    for (const item of PIPELINE) {
      const card = node('div', 'stage ' + (states[item[0]] || 'pending'));
      card.appendChild(node('b', null, item[1]));
      card.appendChild(document.createTextNode(item[2]));
      pipeline.appendChild(card);
    }
  }

  function pickArtifact(artifacts) {
    if (!artifacts || artifacts.length === 0) return null;
    const withPreview = artifacts.filter(function (a) { return a.preview && a.preview.length > 0; });
    if (withPreview.length === 0) return null;
    const preferred = withPreview.filter(function (a) {
      return !/(^|\\/)(__init__\\.py|conftest\\.py|test_readiness\\.py)$/.test(a.path);
    });
    const pool = preferred.length > 0 ? preferred : withPreview;
    return pool.slice().sort(function (a, b) { return b.mtimeMs - a.mtimeMs; })[0];
  }

  function render(s) {
    current = s;
    const artifacts = s.artifacts || [];
    renderPipeline(s);
    document.getElementById('phase').textContent = phaseText(s);
    document.getElementById('statusline').textContent = s.waiting ? '' : ('stage=' + (s.stage || '?') + ' · status=' + (s.status || '?'));
    document.getElementById('wf').textContent = s.workflowId ? ('workflow ' + s.workflowId.slice(0, 8)) : '';
    const objective = artifacts.find(function (a) { return a.key === 'objective'; });
    document.getElementById('objective').textContent = objective ? objective.preview.slice(0, 180) : '—';

    const approvals = s.approvals || {};
    badge(document.getElementById('ap-req'), approvals.requirements || 'pending');
    badge(document.getElementById('ap-arch'), approvals.architecture || 'pending');
    badge(document.getElementById('ap-final'), approvals.final || 'pending');

    document.getElementById('retries').textContent = (s.retryCount || 0) + ' / 3';
    const checksBox = document.getElementById('checks');
    checksBox.replaceChildren();
    const checks = s.testResults && Array.isArray(s.testResults.checks) ? s.testResults.checks : [];
    if (checks.length === 0) {
      checksBox.appendChild(node('span', 'empty', 'Validation has not run yet.'));
    } else {
      for (const check of checks) {
        const row = node('div', 'check');
        row.appendChild(node('span', null, check.name + ' (exit ' + check.exit_code + ')'));
        row.appendChild(node('span', check.passed ? 'ok' : 'bad', check.passed ? 'PASS' : 'FAIL'));
        checksBox.appendChild(row);
      }
      if (s.testResults && s.testResults.readiness_passed) {
        const row = node('div', 'check');
        row.appendChild(node('span', null, 'readiness probe'));
        row.appendChild(node('span', 'ok', 'PASS'));
        checksBox.appendChild(row);
      }
    }
    const error = document.getElementById('error');
    if (s.status === 'failed' && s.errorDetails) {
      error.style.display = 'block';
      error.textContent = JSON.stringify(s.errorDetails, null, 2).slice(0, 700);
    } else {
      error.style.display = 'none';
      error.textContent = '';
    }

    const review = s.reviewResult;
    const reviewState = document.getElementById('review-state');
    if (review && Object.keys(review).length) {
      badge(reviewState, review.blocking ? 'blocked' : 'clean');
      document.getElementById('review-summary').textContent = review.summary || '';
    } else {
      badge(reviewState, 'not run');
      document.getElementById('review-summary').textContent = '';
    }

    const chips = document.getElementById('chips');
    chips.replaceChildren();
    const chosen = pickArtifact(artifacts);
    selected = chosen ? chosen.key : null;
    for (const artifact of artifacts) {
      const chip = node('span', 'chip' + (artifact.key === selected ? ' selected' : ''), artifact.path + ' · ' + Math.max(1, Math.round(artifact.size / 1024)) + ' KB');
      chips.appendChild(chip);
    }
    const preview = document.getElementById('preview');
    const meta = document.getElementById('artifact-meta');
    if (chosen) {
      preview.textContent = chosen.preview;
      meta.textContent = chosen.path + ' · ' + chosen.size + ' bytes';
    } else if (artifacts.length > 0) {
      preview.textContent = 'No text preview available yet.';
      meta.textContent = artifacts.length + ' artifacts';
    } else {
      preview.textContent = 'Waiting for the first stage output…';
      meta.textContent = '';
    }
  }

  async function tick() {
    try {
      const response = await fetch('/state', { cache: 'no-store' });
      if (response.ok) render(await response.json());
    } catch (error) {
      document.getElementById('phase').textContent = 'Dashboard disconnected: ' + error;
    }
  }

  setInterval(function () {
    const seconds = Math.floor((Date.now() - startedAt) / 1000);
    const mm = String(Math.floor(seconds / 60)).padStart(2, '0');
    const ss = String(seconds % 60).padStart(2, '0');
    const now = new Date();
    document.getElementById('clock').textContent = 'elapsed ' + mm + ':' + ss + ' · ' + now.toTimeString().slice(0, 8);
  }, 250);
  setInterval(tick, 500);
  tick();
</script>
</body>
</html>`;

export async function startSdlcDashboard(rootProvider: () => string): Promise<SdlcDashboard> {
  const server = createServer(async (request, response) => {
    const url = request.url ?? '/';
    if (url === '/state') {
      try {
        const payload = await snapshot(rootProvider());
        response.writeHead(200, {
          'Content-Type': 'application/json; charset=utf-8',
          'Cache-Control': 'no-store',
        });
        response.end(JSON.stringify(payload));
      } catch (error) {
        response.writeHead(500, { 'Content-Type': 'text/plain; charset=utf-8' });
        response.end(String(error));
      }
      return;
    }
    if (url === '/' || url.startsWith('/?')) {
      response.writeHead(200, {
        'Content-Type': 'text/html; charset=utf-8',
        'Cache-Control': 'no-store',
      });
      response.end(PAGE);
      return;
    }
    response.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8' });
    response.end('not found');
  });
  const { promise: listening, resolve: onListening, reject: onListenError } =
    Promise.withResolvers<void>();
  server.once('error', onListenError);
  server.listen(0, '127.0.0.1', onListening);
  await listening;
  const address = server.address() as AddressInfo;
  return {
    url: `http://127.0.0.1:${address.port}/`,
    close: () => {
      const { promise, resolve } = Promise.withResolvers<void>();
      server.close(resolve);
      return promise;
    },
  };
}
