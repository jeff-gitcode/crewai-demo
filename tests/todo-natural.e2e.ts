import { test } from "@e2e-dev/web";
import { expect } from "e2e";

test.skipIf(!process.env.E2E_NATURAL_LANGUAGE)(
  "a natural-language agent verifies the local API docs",
  { tags: ["natural-language"], video: "on" },
  async ({ app, agent, screen, browser }) => {
    await app.open("/docs");
    await agent.act(
      "Verify this is the Todo API documentation and that it exposes a POST /todos operation. Do not modify the app or data.",
    );
    await expect(screen.getByRole("heading", "Todo API 0.1.0 OAS 3.1")).toBeVisible();
    await expect(browser).toHaveURL("/docs");
  },
);
