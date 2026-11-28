import { test } from "@e2e-dev/web";
import { expect } from "e2e";

test("Todo OpenAPI documentation loads locally", async ({ app, screen, browser }) => {
  await app.open("/docs");

  await expect(
    screen.getByRole("heading", "Todo API 0.1.0 OAS 3.1"),
  ).toBeVisible();
  await expect(browser).toHaveURL("/docs");
});
