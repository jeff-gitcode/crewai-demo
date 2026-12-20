import type { E2EConfig } from 'e2e';
import { web } from '@e2e-dev/web';
import { htmlReporter } from '@e2e-dev/html-reporter';
import { opencodeConsole } from 'e2e/oauth/opencode-console';
import { allureReporter } from './scripts/allure-reporter.mjs';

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
  trace: 'on',
  video: 'on',
  workers: 1,
  reporters: ['list', 'junit', 'ctrf', htmlReporter(), allureReporter],
} satisfies E2EConfig;
