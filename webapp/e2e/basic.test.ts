import { expect, test } from "@playwright/test";

test("has app title", async ({ page }) => {
  await page.goto("/");
  await expect(page).toHaveTitle(/LocalPersonalAgent/i);
});
