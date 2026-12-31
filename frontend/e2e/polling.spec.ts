import { expect, test } from "@playwright/test";

test("ten virtual idle minutes on a settled detail page", async ({ page }) => {
  await page.clock.install();
  await page.goto("/");
  await expect(page.locator(".mode")).toHaveText("replay");
  await page.getByRole("button", { name: /Matching terms/ }).click();
  await page.getByRole("button", { name: "Run investigation" }).click();
  await expect(page.getByText("Review findings")).toBeVisible();
  await page.clock.pauseAt(
    new Date((await page.evaluate(() => Date.now())) + 1000),
  );
  let reads = 0;
  let errors = 0;
  page.on("response", (r) => {
    if (r.request().method() === "GET" && r.url().includes("/api/v1/")) {
      reads++;
      if (r.status() !== 204) errors++;
    }
  });
  for (let second = 0; second < 600; second++) {
    await page.clock.fastForward(1000);
    // Network requests still use the real clock.
    await page.waitForTimeout(15);
  }
  console.log("Idle detail responses", reads, "non-204", errors);
  expect(reads).toBeGreaterThan(25);
  expect(reads).toBeLessThan(60);
  expect(errors).toBe(0);
});
