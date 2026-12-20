import type { E2EConfig } from 'e2e';
import { web } from '@e2e-dev/web';
import { opencodeConsole } from 'e2e/oauth/opencode-console';

const app = {
  url: process.env.APP_URL ?? 'http://127.0.0.1:18080',
  command: {
    executable: 'python',
    args: [
      '-m',
      'uvicorn',
      'crewai_sdlc_poc.generated_todo_app.main:app',
      '--app-dir',
      'crewai_sdlc_poc/src',
      '--host',
      '127.0.0.1',
      '--port',
      '18080',
    ],
    reuseExisting: true,
    startupTimeout: 60_000,
    log: '.e2e/logs/app.log',
  },
};

export default {
  tests: 'tests/**/*.e2e.ts',
  targets: [{ name: 'chromium', engine: web(), app }],
  agents: {
    default: {
      model: opencodeConsole('go/hy4-flash'),
      system: 'You are a thorough QA agent. Verify every outcome on screen.',
    },
  },
  workers: 1,
} satisfies E2EConfig;
