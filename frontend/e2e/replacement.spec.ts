import { expect, test } from "@playwright/test";
import { readFileSync } from "node:fs";
import { resolve, dirname } from "node:path";

test("approved replacement retains provenance and rejects untrusted bytes", async ({
  page,
}) => {
  const approved = process.env.EVIDRA_REPLACEMENT_PDF;
  test.skip(
    !approved,
    "Requires a matching synthetic PDF in the isolated operator catalog",
  );
  await page.goto("/");
  await page.getByRole("button", { name: /Disputed charges/ }).click();
  await page.getByRole("button", { name: "Run investigation" }).waitFor();
  await page.getByRole("button", { name: /Loan agreement/ }).click();
  await page.getByText("Replace synthetic document").click();
  const input = page.getByLabel("Replacement file");
  await input.setInputFiles({
    name: "unapproved.pdf",
    mimeType: "application/pdf",
    buffer: Buffer.from("%PDF-1.4\n"),
  });
  await page.getByRole("button", { name: "Register replacement" }).click();
  await expect(page.getByRole("status")).toContainText(
    "outside the operator-approved synthetic catalog",
  );
  await input.setInputFiles({
    name: "revised.pdf",
    mimeType: "application/pdf",
    buffer: readFileSync(approved!),
  });
  await page.getByRole("button", { name: "Register replacement" }).click();
  await expect(page.getByText("Version 2 · Page 1")).toBeVisible();
  await expect(page.getByText("Fee: 21,500.00")).toBeVisible();
  await expect(
    page.getByRole("img", { name: "Original source document preview" }),
  ).toHaveAttribute("width", /^[1-9]\d+$/);
  const oldReport = page.waitForEvent("download");
  await page.getByRole("button", { name: "Download source version 1" }).click();
  expect((await oldReport).suggestedFilename()).toBe("agreement-v1.pdf");

  await page.getByLabel("Source version").selectOption({ label: "Version 1" });
  await expect(page.getByText("Fee: 20,000.00")).toBeVisible();
  await expect(page.getByText("Correct a field")).toHaveCount(0);
  await page
    .getByLabel("Source version")
    .selectOption({ label: "Version 2 (current)" });
  await page.getByText("Correct a field").click();
  await page.getByLabel("Corrected value").fill("21000");
  await page
    .getByLabel("Reason for correction")
    .fill("Operator flagged a transcription error");
  await page.getByRole("button", { name: "Record correction" }).click();
  await expect(page.getByText(/Prior value 21500.00/)).toContainText(
    "Operator flagged",
  );
});

test("case-scoped catalog and second layout", async ({ page }) => {
  const approved = process.env.EVIDRA_REPLACEMENT_PDF;
  test.skip(!approved, "Requires a mounted catalog");
  const folder = resolve(dirname(approved!), "..");
  await page.goto("/");
  const button = (name: string | RegExp) => page.getByRole("button", { name });
  await button(/Disputed charges/).click();
  await button("Run investigation").waitFor();
  await button(/Loan agreement/).click();
  await page.getByLabel("Source document").selectOption("insurance");
  await expect(page.getByText("Replace synthetic document")).toHaveCount(0);
  await page.getByLabel("Source document").selectOption("kfs");
  await page.getByText("Replace synthetic document").click();
  await page
    .getByLabel("Replacement file")
    .setInputFiles(resolve(folder, "kfs/revised.pdf"));
  await button("Register replacement").click();
  await expect(page.getByText("Disclosure = NONE")).toBeVisible();
  await button("Overview").click();
  await button("Run investigation").click();
  await expect(page.getByText(/KFS premium disclosure.*absent/)).toBeVisible();
  await button("Open as borrower").click();
  await page
    .getByLabel(/Approved synthetic attachment/)
    .setInputFiles(resolve(folder, "attachments/statement.pdf"));
  await page.getByRole("textbox").fill("I have a statement.");
  await page.getByRole("checkbox").check();
  await button("Confirm reply").click();
  await expect(button("Download reported attachment")).toBeVisible();
});

test("reviewer closes a schedule discrepancy without credit", async ({
  page,
}) => {
  const approved = process.env.EVIDRA_REPLACEMENT_PDF;
  test.skip(!approved, "Requires the synthetic schedule catalog");
  const button = (name: string | RegExp) => page.getByRole("button", { name });
  await page.goto("/");
  await button(/Matching terms/).click();
  await button("Run investigation").waitFor();
  await button(/Repayment schedule/).click();
  await page.getByText("Replace synthetic document").click();
  await page
    .getByLabel("Replacement file")
    .setInputFiles(
      resolve(dirname(approved!), "../../DEMO-MSME-002/schedule/35.pdf"),
    );
  await button("Register replacement").click();
  await expect(page.getByText("Version 2 · Page 1")).toBeVisible();
  await button("Overview").click();
  await button("Run investigation").click();
  await button("Open as borrower").click();
  await page.getByRole("textbox").fill("I have no other schedule.");
  await page.getByRole("checkbox").check();
  await button("Confirm reply").click();
  await expect(page.getByText("No open question.")).toBeVisible();
  await page.getByLabel("Demo role").selectOption("reviewer");
  await page.getByText("Review schedule finding").click();
  await page.getByLabel("schedule outcome").selectOption("supported_no_action");
  await page
    .getByLabel("schedule evidence rationale")
    .fill("35 monthly instalments versus 36 months. No receipt difference.");
  await button("Save schedule decision").click();
  await page
    .getByPlaceholder("Reviewer reason")
    .fill("No monetary remedy supported.");
  await button("Record disposition and close").click();
  await expect(page.getByText("Investigation closed")).toBeVisible();
  await expect(page.getByText(/Read-back verified/)).toHaveCount(0);
});
