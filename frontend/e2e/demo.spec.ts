import { test, expect } from "@playwright/test";
for (const ending of ["timeout", "incorrect", "task"]) {
  test("synthetic dispute · " + ending, async ({ page }) => {
    await page.goto("/");
    const button = (name: string | RegExp) =>
      page.getByRole("button", { name });
    await button(/Disputed charges/).click();
    await button("Run investigation").click();
    await expect(page.getByText("₹35,000", { exact: true })).toBeVisible();
    await button(/Key Facts Statement/).click();
    await expect(page.getByText(/Fee: 10,000/)).toBeVisible();
    await expect(page.locator("canvas")).toHaveAttribute(
      "width",
      /^[1-9][0-9]+$/,
    );
    await button("Overview").click();
    await button("Open as borrower").click();
    await page
      .getByRole("textbox")
      .fill("मुझे 955000 रुपये मिले। मैंने अनुमति नहीं दी।");
    await page.getByRole("checkbox").check();
    await button("Confirm reply").click();
    await expect(page.getByText("No open question.")).toBeVisible();
    await page.getByLabel("Demo role").selectOption("analyst");
    if (ending !== "task")
      await page.getByLabel(/Sandbox behaviour/).selectOption(ending);
    await button(
      ending === "task" ? "Propose review task" : /Propose ₹/,
    ).click();
    await button("Open as reviewer").click();
    await page
      .getByPlaceholder("Reviewer reason")
      .fill("Synthetic reviewer decision");
    await button("approve").click();
    if (ending === "incorrect") {
      await expect(page.getByText("Verification exception")).toBeVisible();
      return;
    }
    await expect(page.getByText("Read-back verified")).toBeVisible();
    if (ending === "task") {
      await expect(button(/Record disposition/)).toHaveCount(0);
      return;
    }
    await expect(page.getByText(/Read-back total ₹9,90,000/)).toBeVisible();
    for (const k of ["fee", "insurance"])
      await page
        .getByLabel(k + " disposition")
        .fill("Resolved by verified credit");
    await page
      .getByPlaceholder("Reviewer reason")
      .fill("Both adjustments reconciled");
    await button("Record disposition and close").click();
    await expect(page.getByText("Investigation closed")).toBeVisible();
    const download = page.waitForEvent("download");
    await button("Report").click();
    expect((await download).suggestedFilename()).toContain("DEMO-MSME-001");
    await page.getByLabel("Tenant").selectOption("Nila Bank");
    await expect(page.getByText(/No cases yet/)).toBeVisible();
  });
}
