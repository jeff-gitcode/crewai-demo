import type { E2EConfig } from "e2e";
import { web } from "@e2e-dev/web";

export default {
  tests: "tests/**/*.e2e.ts",
  workers: 1,
  video: "on",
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
