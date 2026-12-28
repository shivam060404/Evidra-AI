import { test, expect } from "@playwright/test";

for (const scenario of ["Matching terms", "Unreadable credit"]) {
  test("Control · " + scenario, async ({ page }) => {
    await page.goto("/");
    await expect(page.locator(".mode")).toHaveText("replay");
    const button = (name: string | RegExp) =>
      page.getByRole("button", { name });
    await button(new RegExp(scenario)).click();
    await button("Run investigation").click();
    await expect(page.getByText("Review findings")).toBeVisible();
    await expect(button(/Propose ₹/)).toHaveCount(0);
    await expect(page.locator(".comparison button")).toHaveCount(3);
    await button("Inspect Agreement processing fee").click();
    await expect(
      page.getByRole("combobox", { name: "Source document", exact: true }),
    ).toHaveValue("agreement");
    await expect(page.locator("canvas")).toHaveAttribute(
      "width",
      /^[1-9][0-9]+$/,
    );
    await button("Overview").click();
    if (scenario === "Unreadable credit") {
      await expect(page.getByText("statement needs review")).toBeVisible();
      await expect(button("Propose review task")).toBeVisible();
      return;
    }
    await expect(button("Propose review task")).toHaveCount(0);
    await page.getByLabel("Demo role").selectOption("reviewer");
    await page
      .getByLabel("Reviewer reason")
      .fill("Matching synthetic figures reviewed");
    await button(/Record disposition/).click();
    await expect(page.getByText("Investigation closed")).toBeVisible();
    await button("Activity").click();
    await expect(page.getByText(/Disposition recorded/)).toHaveCount(1);
  });
}
