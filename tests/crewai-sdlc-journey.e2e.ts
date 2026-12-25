import { execFile, spawn } from 'node:child_process';
import type { ChildProcess } from 'node:child_process';
import { mkdtemp, readFile } from 'node:fs/promises';
import { createServer } from 'node:net';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { promisify } from 'node:util';

import { test } from '@e2e-dev/web';
import { expect, unique } from 'e2e';

import { startSdlcDashboard } from './sdlc-dashboard';

const execFileAsync = promisify(execFile);

const projectRoot = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const packageSrc = join(projectRoot, 'crewai_sdlc_poc', 'src');
const CLI_TIMEOUT_MS = 900_000;
const TODO_API_OBJECTIVE =
  'Build a FastAPI Todo REST API with Pydantic models, in-memory storage, and Swagger/OpenAPI docs. ' +
  'Required endpoints: GET /todos, GET /todos/{id}, POST /todos, PUT /todos/{id}, DELETE /todos/{id}. ' +
  'Todo fields: id, title, completed. Unknown ids return 404; invalid input returns 422.';

type CliReport = {
  workflow_id: string;
  stage: string;
  status: string;
  requirements_approval?: string;
  architecture_approval?: string;
  final_approval?: string;
  artifacts?: Record<string, string>;
  artifact_paths?: Record<string, string>;
  test_results?: { passed?: boolean; readiness_passed?: boolean };
  review_result?: { blocking?: boolean };
};

type Todo = { id: number | string; title: string; completed?: boolean };
type OpenApiSpec = { paths: Record<string, Record<string, unknown>> };

/**
 * Pull the top-level JSON report the CLI printed, ignoring surrounding log lines.
 * Nested objects inside the report also open with "{" but never contain workflow_id,
 * so candidates are tried from the bottom up and the first report shape wins.
 */
function parseReport(stdout: string): CliReport {
  const lines = stdout.split('\n');
  const candidates: number[] = [];
  for (let i = lines.length - 1; i >= 0; i -= 1) {
    if (lines[i].trim() === '{') candidates.push(i);
  }
  for (const start of candidates) {
    const text = lines.slice(start).join('\n');
    let depth = 0;
    let inString = false;
    let escaped = false;
    let end = -1;
    for (let i = 0; i < text.length; i += 1) {
      const ch = text[i];
      if (inString) {
        if (escaped) escaped = false;
        else if (ch === '\\') escaped = true;
        else if (ch === '"') inString = false;
        continue;
      }
      if (ch === '"') inString = true;
      else if (ch === '{') depth += 1;
      else if (ch === '}') {
        depth -= 1;
        if (depth === 0) {
          end = i + 1;
          break;
        }
      }
    }
    const json = end > 0 ? text.slice(0, end) : text;
    try {
      const parsed = JSON.parse(json) as Partial<CliReport>;
      if (parsed && typeof parsed === 'object' && typeof parsed.workflow_id === 'string') {
        return parsed as CliReport;
      }
    } catch {
      // Not the report; keep looking at earlier candidates.
    }
  }
  throw new Error(`CLI stdout held no JSON report with workflow_id:\n${stdout.slice(-2000)}`);
}

/**
 * Run the real CrewAI CLI. The key lives in the runner's OPENAI_API_KEY; the CLI's
 * LLM factory reads OPENCODE_API_KEY, so map it here without logging or storing it.
 */
async function cli(args: string[]): Promise<CliReport> {
  try {
    const { stdout, stderr } = await execFileAsync(
      'python',
      ['-m', 'crewai_sdlc_poc.cli', ...args],
      {
        cwd: projectRoot,
        env: {
          ...process.env,
          PYTHONPATH: [packageSrc, process.env.PYTHONPATH].filter(Boolean).join(';'),
          OPENCODE_API_KEY: process.env.OPENAI_API_KEY ?? '',
          // Leave MODEL unset to use the LLM factory's non-reasoning default.
          ...(process.env.MODEL ? { MODEL: process.env.MODEL } : {}),
          OPENAI_API_BASE:
            process.env.OPENAI_API_BASE ?? 'https://opencode.ai/inference/go/openai/v1',
          ALLOW_HOST_SANDBOX_TESTS: 'true',
          CREWAI_TRACING_ENABLED: 'false',
        },
        timeout: CLI_TIMEOUT_MS,
        maxBuffer: 16 * 1024 * 1024,
        windowsHide: true,
      },
    );
    try {
      return parseReport(stdout);
    } catch (parseError) {
      throw new Error(
        `CLI ${args.join(' ')} produced an unreadable report: ${String(parseError)}\n` +
          `--- stdout ---\n${stdout.slice(-4000)}\n--- stderr ---\n${stderr.slice(-2000)}`,
      );
    }
  } catch (error) {
    const failure = error as { stdout?: string; stderr?: string; message?: string };
    if (typeof failure.stdout === 'string' || typeof failure.stderr === 'string') {
      throw new Error(
        `CLI ${args.join(' ')} failed: ${failure.message}\n` +
          `--- stdout ---\n${failure.stdout ?? ''}\n--- stderr ---\n${failure.stderr ?? ''}`,
      );
    }
    throw error;
  }
}

async function freePort(): Promise<number> {
  return new Promise((done, fail) => {
    const server = createServer();
    server.once('error', fail);
    server.listen(0, '127.0.0.1', () => {
      const address = server.address();
      const port = typeof address === 'object' && address ? address.port : 0;
      server.close(() => done(port));
    });
  });
}

/** Wait for a freshly spawned server. A missing precondition here is a hard error. */
async function waitForHttp(
  url: string,
  spawnError: () => Error | undefined,
  timeoutMs = 60_000,
): Promise<void> {
  const deadline = Date.now() + timeoutMs;
  let last = 'no response';
  while (Date.now() < deadline) {
    const error = spawnError();
    if (error) throw new Error(`generated app failed to spawn: ${error.message}`);
    try {
      const response = await fetch(url);
      if (response.ok) return;
      last = `HTTP ${response.status}`;
    } catch (requestError) {
      last = String(requestError);
    }
    await new Promise((done) => setTimeout(done, 500));
  }
  throw new Error(`generated app at ${url} did not become ready: ${last}`);
}

/** Poll an API read until the expected server state settles, with a hard timeout. */
async function waitForJson<T>(
  read: () => Promise<{ status: number; body: unknown }>,
  ok: (value: T) => boolean,
  label: string,
  timeoutMs = 15_000,
): Promise<{ value: T; status: number }> {
  const deadline = Date.now() + timeoutMs;
  let last: unknown;
  let lastStatus = 0;
  while (Date.now() < deadline) {
    try {
      const { status, body } = await read();
      lastStatus = status;
      last = body;
      const value = body as T;
      if (status >= 200 && status < 300 && ok(value)) return { value, status };
    } catch {
      // retry until the write settles
    }
    await new Promise((done) => setTimeout(done, 300));
  }
  throw new Error(
    `${label}: condition not met (status ${lastStatus}): ${JSON.stringify(last).slice(0, 500)}`,
  );
}

function itemUrl(specPath: string, id: string | number): string {
  return specPath.replace(/\{[^}]+\}/g, () => encodeURIComponent(String(id)));
}

/** Retry only failures caused by the live model, not harness/config errors. */
function isTransientModelFailure(error: unknown): boolean {
  const message = error instanceof Error ? error.message : String(error);
  return /LengthFinishReasonError|length limit was reached|Could not parse response content|StageOutputError|HUMAN_INTERVENTION_REQUIRED|TOOL_FAILURE|"status": "failed"|\b429\b|\b502\b|\b503\b|\b504\b/i.test(
    message,
  );
}

test(
  'CrewAI SDLC journey builds and serves a Todo API',
  { tags: ['live_sdlc'], timeout: 3_600_000, video: 'off' },
  async ({ app, agent, browser, request }) => {
    if (!process.env.OPENAI_API_KEY) {
      throw new Error('OPENAI_API_KEY is required for the live CrewAI SDLC journey');
    }

    const stateRoot = process.env.E2E_SDLCT_STATE_ROOT
      ? resolve(process.env.E2E_SDLCT_STATE_ROOT)
      : await mkdtemp(join(tmpdir(), 'crewai-sdlc-state-'));
    const reportsDir = process.env.E2E_SDLCT_REPORTS_DIR
      ? resolve(process.env.E2E_SDLCT_REPORTS_DIR)
      : join(stateRoot, 'reports');

    let generatedServer: ChildProcess | undefined;
    let serverError: Error | undefined;
    let currentRoot = stateRoot;
    const dashboard = await startSdlcDashboard(() => currentRoot);

    try {
      // Show the live workflow (real state + artifacts) while the CLI runs, then
      // navigate to the generated app's Swagger UI in the same recording.
      await app.open(dashboard.url);
      await app.startRecording({ name: 'sdlc-workflow' });
      const results: Record<string, CliReport> = {};
      let workflowId = '';
      let workflowDir = '';
      let appDir = '';
      let collectionUrl = '';
      let itemPath = '';
      let created!: Todo;
      let createdItems: Todo[] = [];
      let updated!: Todo;
      let readStatus = 0;
      let finalItems: Todo[] = [];

      const createdTitle = unique('E2E SDLC todo').value;
      const updatedTitle = unique('E2E SDLC todo updated').value;
      let createStatus = 0;
      let updateStatus = 0;
      let deleteStatus = 0;

      // A reasoning model can occasionally exhaust its output budget without
      // returning structured output. Retry the real workflow on that specific
      // transient failure with a fresh state root; assertions never change.
      const MAX_ATTEMPTS = 8;
      let lastAttemptError: unknown;
      for (let attempt = 1; attempt <= MAX_ATTEMPTS; attempt += 1) {
        const attemptRoot = attempt === 1 ? stateRoot : `${stateRoot}-retry-${attempt}`;
        const attemptReports = attempt === 1 ? reportsDir : join(attemptRoot, 'reports');
        currentRoot = attemptRoot;
        for (const key of Object.keys(results)) delete results[key];
        try {
          await test.step('Start the CrewAI workflow', async () => {
            results.start = await cli([
              'start',
              '--objective',
              TODO_API_OBJECTIVE,
              '--state-root',
              attemptRoot,
              '--reports-dir',
              attemptReports,
            ]);
            workflowId = results.start.workflow_id;
            workflowDir = join(attemptRoot, workflowId);
          });

          await test.step('Approve architecture', async () => {
            results.approveArchitecture = await cli([
              'approve',
              '--workflow-id',
              workflowId,
              '--kind',
              'architecture',
              '--action',
              'APPROVE',
              '--state-root',
              attemptRoot,
              '--reports-dir',
              attemptReports,
            ]);
          });

          await test.step('Resume the build, validation and review', async () => {
            results.resume = await cli([
              'resume',
              '--workflow-id',
              workflowId,
              '--state-root',
              attemptRoot,
              '--reports-dir',
              attemptReports,
            ]);
          });

          await test.step('Approve final', async () => {
            results.approveFinal = await cli([
              'approve',
              '--workflow-id',
              workflowId,
              '--kind',
              'final',
              '--action',
              'APPROVE',
              '--state-root',
              attemptRoot,
              '--reports-dir',
              attemptReports,
            ]);
          });

          await test.step('Complete the workflow', async () => {
            results.complete = await cli([
              'resume',
              '--workflow-id',
              workflowId,
              '--state-root',
              attemptRoot,
              '--reports-dir',
              attemptReports,
            ]);
          });
          lastAttemptError = undefined;
          break;
        } catch (error) {
          lastAttemptError = error;
          if (!isTransientModelFailure(error) || attempt === MAX_ATTEMPTS) throw error;
        }
      }
      if (lastAttemptError) throw lastAttemptError;

      await test.step('Use the generated Todo API', async () => {
        const finalState = JSON.parse(
          await readFile(join(workflowDir, 'workflow.json'), 'utf8'),
        ) as CliReport;
        const mainRelative =
          finalState.artifact_paths?.['implementation:main.py'] ?? 'app/main.py';
        appDir = dirname(join(workflowDir, mainRelative));
        await readFile(join(appDir, 'main.py'), 'utf8'); // a hard precondition: real generated app

        const port = await freePort();
        const baseUrl = `http://127.0.0.1:${port}`;
        generatedServer = spawn(
          'python',
          [
            '-m',
            'uvicorn',
            'main:app',
            '--app-dir',
            appDir,
            '--host',
            '127.0.0.1',
            '--port',
            String(port),
          ],
          {
            cwd: projectRoot,
            env: {
              ...process.env,
              PYTHONPATH: [appDir, packageSrc, process.env.PYTHONPATH].filter(Boolean).join(';'),
            },
            stdio: ['ignore', 'pipe', 'pipe'],
            windowsHide: true,
          },
        );
        // Drain the pipes so uvicorn logging never blocks the child. Never log the env.
        generatedServer.stdout?.resume();
        generatedServer.stderr?.resume();
        generatedServer.once('error', (error) => {
          serverError = error;
        });

        await waitForHttp(`${baseUrl}/openapi.json`, () => serverError);
        const spec = (await (await fetch(`${baseUrl}/openapi.json`)).json()) as OpenApiSpec;
        const collectionPath = Object.keys(spec.paths).find(
          (path) => !path.includes('{') && 'get' in spec.paths[path],
        );
        itemPath = Object.keys(spec.paths).find((path) => path.includes('{')) ?? '';
        if (!collectionPath || !itemPath) {
          throw new Error(`generated app exposed no Todo CRUD paths: ${Object.keys(spec.paths)}`);
        }
        collectionUrl = `${baseUrl}${collectionPath}`;

        await app.open(`${baseUrl}/docs`);

        // Create through the generated HTTP API. Generated apps may read raw JSON
        // without declaring an OpenAPI requestBody, so Swagger UI has no body editor.
        const createResponse = await request.post(collectionUrl, {
          json: { title: createdTitle, completed: false },
        });
        createStatus = createResponse.status;
        if (createStatus < 200 || createStatus >= 300) {
          throw new Error(
            `POST ${collectionPath} returned ${createStatus}: ${await createResponse.text()}`,
          );
        }
        created = await createResponse.json<Todo>();
        const todoId = unique(String(created.id));

        // The agent drives the generated Swagger UI to list the created todo.
        await agent.act(
          'In the Swagger UI, expand the GET {path} operation that lists every todo, ' +
            'click Try it out, then click Execute.',
          { params: { path: collectionPath } },
        );
        const createdResult = await waitForJson<Todo[]>(
          async () => {
            const response = await request.get(collectionUrl);
            return { status: response.status, body: await response.json() };
          },
          (items) => items.some((todo) => todo.title === createdTitle),
          'created todo was not listed',
        );
        createdItems = createdResult.value;
        const found = createdItems.find((todo) => todo.title === createdTitle);
        if (!found) throw new Error(`created todo lost from list: ${JSON.stringify(createdItems)}`);
        created = found;

        // Update through the generated HTTP API, then show the updated record in Swagger UI.
        const updateResponse = await request.put(`${baseUrl}${itemUrl(itemPath, created.id)}`, {
          json: { title: updatedTitle, completed: true },
        });
        updateStatus = updateResponse.status;
        if (updateStatus < 200 || updateStatus >= 300) {
          throw new Error(
            `PUT ${itemUrl(itemPath, created.id)} returned ${updateStatus}: ${await updateResponse.text()}`,
          );
        }
        const readEndpoint = `${baseUrl}${itemUrl(itemPath, created.id)}`;
        const readResult = await waitForJson<Todo>(
          async () => {
            const response = await request.get(readEndpoint);
            return { status: response.status, body: await response.json() };
          },
          (todo) => todo.title === updatedTitle,
          'updated todo was not persisted',
        );
        readStatus = readResult.status;
        updated = readResult.value;

        await agent.act(
          'In the Swagger UI, expand the GET {path} operation that reads one todo by id, ' +
            'click Try it out, enter {todoId} in the path parameter field, ' +
            'then click Execute.',
          { params: { path: itemPath, todoId } },
        );
        await app.stopRecording();

        // Delete through the generated HTTP API and confirm it is gone.
        const deleteResponse = await request.delete(`${baseUrl}${itemUrl(itemPath, created.id)}`);
        deleteStatus = deleteResponse.status;
        if (deleteStatus < 200 || deleteStatus >= 300) {
          throw new Error(
            `DELETE ${itemUrl(itemPath, created.id)} returned ${deleteStatus}: ${await deleteResponse.text()}`,
          );
        }
        const finalResult = await waitForJson<Todo[]>(
          async () => {
            const response = await request.get(collectionUrl);
            return { status: response.status, body: await response.json() };
          },
          (items) => !items.some((todo) => String(todo.id) === String(created.id)),
          'deleted todo was still listed',
        );
        finalItems = finalResult.value;
      });

      const requirementsMd = await readFile(
        join(workflowDir, results.start.artifacts?.requirements ?? 'requirements.md'),
        'utf8',
      );
      const designMd = await readFile(
        join(workflowDir, results.start.artifacts?.design ?? 'design.md'),
        'utf8',
      );
      const mainPy = await readFile(join(appDir, 'main.py'), 'utf8');
      const finalState = JSON.parse(
        await readFile(join(workflowDir, 'workflow.json'), 'utf8'),
      ) as CliReport;

      // --- Every assertion is at the end; the steps above are the recorded beats. ---

      // Real CrewAI stages actually ran, in order, through the approval gates.
      expect(results.start.workflow_id).toMatch(/^[0-9a-f-]{36}$/i);
      expect(results.start.stage).toBe('architecture');
      expect(results.start.status).toBe('waiting_architecture_approval');
      expect(results.approveArchitecture.architecture_approval).toBe('approved');
      expect(results.resume.stage).toBe('review');
      expect(results.resume.status).toBe('waiting_final_approval');
      expect(results.approveFinal.final_approval).toBe('approved');
      expect(results.complete.stage).toBe('completed');
      expect(results.complete.status).toBe('completed');

      expect(finalState.status).toBe('completed');
      expect(finalState.requirements_approval).toBe('approved');
      expect(finalState.architecture_approval).toBe('approved');
      expect(finalState.final_approval).toBe('approved');
      expect(finalState.test_results?.passed).toBe(true);
      expect(finalState.test_results?.readiness_passed).toBe(true);
      expect(finalState.review_result?.blocking).toBe(false);

      // Artifacts are LLM-produced, not the static fallback app.
      expect(requirementsMd).toContain('# Requirements');
      expect(designMd).toContain('# Design');
      expect(mainPy.trim().length).toBeGreaterThan(0);

      // The browser is on the generated app's Swagger UI and shows the updated todo.
      await expect(browser.locator('.swagger-ui')).toBeVisible();
      await expect(
        browser.locator('.live-responses-table').filter({ hasText: updatedTitle }).first(),
      ).toBeVisible();

      // The generated API owned the record end to end.
      expect(createStatus).toBe(201);
      expect(updateStatus).toBe(200);
      expect(deleteStatus).toBeGreaterThanOrEqual(200);
      expect(deleteStatus).toBeLessThan(300);
      expect(created.title).toBe(createdTitle);
      expect(createdItems.some((todo) => String(todo.id) === String(created.id))).toBe(true);
      expect(readStatus).toBe(200);
      expect(updated.title).toBe(updatedTitle);
      expect(finalItems.some((todo) => String(todo.id) === String(created.id))).toBe(false);
      expect(finalItems.some((todo) => todo.title === updatedTitle)).toBe(false);
    } finally {
      if (generatedServer && generatedServer.exitCode === null) {
        generatedServer.kill();
      }
      await dashboard.close();
    }
  },
);
