import type { E2EConfig } from "e2e";
import { acp } from "@e2e-dev/acp";
import { web } from "@e2e-dev/web";

export default {
  tests: "tests/**/*.e2e.ts",
  workers: 1,
  video: "on",
  agents: {
    default: {
      executor: acp({
        command: "copilot",
        args: ["--acp", "--no-ask-user", "--allow-tool=e2e_step-*"],
        name: "github-copilot-cli",
      }),
    },
  },
  targets: [
    {
      name: "todo-api-docs",
      engine: web(),
      app: {
        url: "http://127.0.0.1:0",
        readyUrl: "http://127.0.0.1:{port}/health",
        command: {
          executable: "uv",
          args: [
            "run",
            "--locked",
            "uvicorn",
            "app.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            "{port}",
            "--workers",
            "1",
            "--no-access-log",
          ],
          log: ".e2e/logs/todo-api.log",
          reuseExisting: false,
        },
      },
    },
  ],
} satisfies E2EConfig;
