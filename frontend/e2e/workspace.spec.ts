import { expect, test } from "@playwright/test";

test("Case search, status filters and small screens", async ({ page }) => {
  await page.goto("/");
  await expect(page.locator(".mode")).toHaveText("replay");
  const fits = async () =>
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth,
      ),
    ).toBe(true);
  for (const width of [1360, 768, 390, 320]) {
    await page.setViewportSize({ width, height: 850 });
    await fits();
  }
  await page.getByRole("button", { name: /Disputed charges/ }).click();
  await page.getByRole("button", { name: "Run investigation" }).click();
  await page.getByRole("button", { name: "Open as borrower" }).waitFor();
  await fits();
  await page.getByRole("button", { name: "All cases" }).click();
  const search = page.getByRole("searchbox");
  await search.fill("no such loan");
  await expect(page.getByText("No cases match your filters.")).toBeVisible();
  await search.fill("msme");
  await page.getByLabel("Filter by status").selectOption("AwaitingEvidence");
  await expect(page.locator("button.tableRow")).toHaveCount(1);
  await fits();
  await page.locator("button.tableRow").click();
  await page.getByRole("button", { name: "Open as borrower" }).click();
  await expect(page.getByLabel("Borrower reply")).toBeVisible();
  await fits();
});

test("idle refresh pauses while hidden and resumes with its cursor", async ({
  page,
}) => {
  let reads = 0;
  page.on("request", (r) => {
    if (r.url().includes("/workspace/changes")) reads++;
  });
  await page.goto("/");
  await expect.poll(() => reads).toBeGreaterThan(0);
  await page.waitForResponse(
    (r) => r.url().includes("/workspace/changes?after=") && r.status() === 204,
  );
  await page.evaluate(() => {
    Object.defineProperty(document, "hidden", {
      configurable: true,
      value: true,
    });
    document.dispatchEvent(new Event("visibilitychange"));
  });
  const paused = reads;
  await page.waitForTimeout(3200);
  expect(reads).toBe(paused);
  const resumed = page.waitForResponse(
    (r) => r.url().includes("/workspace/changes?after=") && r.status() === 204,
  );
  await page.evaluate(() => {
    Reflect.deleteProperty(document, "hidden");
    document.dispatchEvent(new Event("visibilitychange"));
  });
  await resumed;
  expect(reads).toBe(paused + 1);
});
