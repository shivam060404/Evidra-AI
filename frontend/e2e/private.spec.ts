import { test, expect } from "@playwright/test";
import { readFileSync } from "node:fs";

test.use({ trace: "off", screenshot: "off", video: "off" });
test("private pilot · three browser contexts and a verified review task", async ({
  browser,
}) => {
  const source = process.env.PILOT_INVITATIONS;
  test.skip(!source, "Requires a disposable private replay workspace");
  const { invites } = JSON.parse(readFileSync(source!, "utf8"));
  async function signIn(role: string) {
    const page = await browser.newPage();
    await page.goto("/");
    await page.getByRole("button", { name: "Use an invitation code" }).click();
    await page.getByLabel("Invitation code").fill(invites[role]);
    await page.getByRole("button", { name: "Sign in" }).click();
    await expect(page.getByRole("button", { name: "Sign out" })).toBeVisible();
    await expect(page.getByLabel("Demo role")).toHaveCount(0);
    await expect(page.locator(".mode")).toHaveText("replay");
    return page;
  }
  const analyst = await signIn("analyst");
  await analyst.getByRole("button", { name: /Disputed charges/ }).click();
  await analyst.getByRole("button", { name: "Run investigation" }).click();
  await expect(analyst.getByText("Confirm borrower response")).toBeVisible();
  const borrower = await signIn("borrower");
  await borrower.getByRole("button", { name: /DEMO-MSME-001/ }).click();
  if (process.env.EXPECT_NO_CATALOG === "1") {
    await expect(borrower.getByRole("textbox")).toBeVisible();
    await expect(
      borrower.getByLabel(/Approved synthetic attachment/),
    ).toHaveCount(0);
  }
  await borrower.getByRole("textbox").fill("मैंने बीमा की सहमति नहीं दी।");
  await borrower.getByRole("checkbox").check();
  await borrower.getByRole("button", { name: "Confirm reply" }).click();
  await analyst.getByRole("button", { name: "Propose review task" }).click();
  await expect(analyst.getByText("Review proposal")).toBeVisible();
  const reviewer = await signIn("reviewer");
  await reviewer.getByRole("button", { name: /DEMO-MSME-001/ }).click();
  await reviewer
    .getByPlaceholder("Reviewer reason")
    .fill("Request synthetic insurance proof");
  await reviewer.getByRole("button", { name: "approve" }).click();
  await expect(reviewer.getByText("Read-back verified")).toBeVisible();
  await expect(
    reviewer.getByRole("button", { name: /Record disposition/ }),
  ).toHaveCount(0);
  for (const page of [analyst, borrower, reviewer])
    await page.context().close();
});
