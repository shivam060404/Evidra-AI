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
      ending === "task" ? "Propose review task" : /Propose ₹10,000/,
    ).click();
    await button("Open as reviewer").click();
    await expect(
      page.getByRole("heading", { name: "Decision summary" }),
    ).toBeVisible();
    if (ending !== "task")
      await expect(
        page.getByRole("button", { name: /Disbursement statement · fee · v/ }),
      ).toBeVisible();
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
    await expect(page.getByText(/Read-back total ₹9,65,000/)).toBeVisible();
    await expect(
      page.getByText(/Fee credit verified. Insurance remains open/),
    ).toBeVisible();
    await expect(button(/Record disposition/)).toHaveCount(0);
    const download = page.waitForEvent("download");
    await button("Report").click();
    expect((await download).suggestedFilename()).toContain("DEMO-MSME-001");
    await page.getByLabel("Tenant").selectOption("Nila Bank");
    await expect(page.getByText(/No cases yet/)).toBeVisible();
  });
}

test("document offer opens a scoped request and preserves reported evidence", async ({
  page,
}) => {
  await page.goto("/");
  const button = (name: string | RegExp) => page.getByRole("button", { name });
  await button(/Disputed charges/).click();
  await button("Run investigation").click();
  await button("Open as borrower").click();
  await page.getByLabel("Conversation language").selectOption("en-IN");
  await page.getByRole("textbox").fill("I have the signed authorization.");
  await page.getByRole("checkbox").check();
  await button("Confirm reply").click();
  await expect(page.getByText(/स्वीकृत नमूना/)).toBeVisible();
  await page.getByLabel("Conversation language").selectOption("en-IN");
  await expect(
    page.getByText(/signed insurance authorization for this loan/),
  ).toBeVisible();
  await expect(page.getByRole("textbox")).toHaveValue("");
  await expect(page.getByRole("checkbox")).not.toBeChecked();
  await page.getByLabel("Demo role").selectOption("analyst");
  await expect(page.getByText(/Reported · offer/)).toBeVisible();
  await expect(button(/Propose ₹/)).toHaveCount(0);
});

test("reported credit difference stays blocked after a missing receipt", async ({
  page,
}) => {
  await page.goto("/");
  const button = (name: string | RegExp) => page.getByRole("button", { name });
  await button(/Disputed charges/).click();
  await button("Run investigation").click();
  await button("Open as borrower").click();
  async function reply(text: string) {
    await page.getByLabel("Conversation language").selectOption("en-IN");
    await page.getByRole("textbox").fill(text);
    await page.getByRole("checkbox").check();
    await button("Confirm reply").click();
  }
  await reply("I received INR 900000.");
  await expect(page.getByText(/मूल रकम/)).toBeVisible();
  await reply("I cannot find my receipt.");
  await expect(page.getByText("No open question.")).toBeVisible();
  await page.getByLabel("Demo role").selectOption("analyst");
  await expect(page.getByText(/Reported credit differs/)).toBeVisible();
  await expect(button("Propose review task")).toBeVisible();
  await expect(button(/Propose ₹/)).toHaveCount(0);
});

test("two fee allocations preserve prior credit and leave insurance open", async ({
  page,
}) => {
  await page.goto("/");
  const button = (name: string | RegExp) => page.getByRole("button", { name });
  await button(/Disputed charges/).click();
  await button("Run investigation").click();
  await button("Open as borrower").click();
  await page.getByRole("textbox").fill("I did not agree.");
  await page.getByRole("checkbox").check();
  await button("Confirm reply").click();
  await expect(page.getByText("No open question.")).toBeVisible();
  for (const [i, amount] of ["4000.25", "5999.75"].entries()) {
    await page.getByLabel("Demo role").selectOption("analyst");
    const input = page.getByLabel(/Fee allocation/);
    await expect(input).toHaveValue(i === 0 ? "10000.00" : "5999.75");
    await input.fill(amount);
    await button(/Propose ₹/).click();
    await button("Open as reviewer").click();
    await page
      .getByPlaceholder("Reviewer reason")
      .fill("Approve only this processing fee portion");
    await button("approve").click();
    await expect(page.getByText("Read-back verified")).toHaveCount(i + 1);
  }
  await expect(page.getByText(/Read-back total ₹9,65,000/)).toBeVisible();
  await page.getByText("Review fee finding").click();
  await page.getByLabel("fee outcome").selectOption("verified_correction");
  await page
    .getByLabel("fee evidence rationale")
    .fill("Two confirmed credits reconcile the excess fee.");
  await button("Save fee decision").click();
  await expect(page.getByText("fee · verified correction")).toBeVisible();
  await expect(button(/Record disposition/)).toHaveCount(0);
});
