import { expect, test } from "@playwright/test";
import { readFileSync } from "node:fs";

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
  await page.getByText("Replace synthetic PDF").click();
  const input = page.getByLabel("Replacement PDF");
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
  await page.getByText("Replace synthetic PDF").click();
  const oldReport = page.waitForEvent("download");
  await page.getByRole("button", { name: "Download source version 1" }).click();
  expect((await oldReport).suggestedFilename()).toBe("agreement-v1.pdf");
});
