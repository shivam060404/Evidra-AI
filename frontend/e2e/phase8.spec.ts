import { test, expect } from "@playwright/test";

test("keyboard case review, timeline and evidence links", async ({ page }) => {
  await page.goto("/");
  await expect(page.locator(".mode")).toHaveText("replay");
  const start = page.getByRole("button", { name: /Disputed charges/ });
  await start.focus();
  await page.keyboard.press("Enter");
  await expect(
    page.getByRole("heading", { name: "DEMO-MSME-001" }),
  ).toBeFocused();
  await page.getByRole("button", { name: "Run investigation" }).click();
  await expect(
    page.getByRole("status").filter({ hasText: "Confirm borrower response" }),
  ).toBeVisible();
  const timeline = page.getByRole("button", { name: "Timeline" });
  await timeline.focus();
  await page.keyboard.press("Space");
  await expect(timeline).toHaveAttribute("aria-pressed", "true");
  await page.getByLabel("Filter findings").selectOption("insurance");
  await expect(
    page.getByText("Authorization remains unverified"),
  ).toBeVisible();
  await expect(page.getByText(/borrower · Due/)).toBeVisible();
  await page.setViewportSize({ width: 360, height: 800 });
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBeTruthy();
  await page
    .getByRole("button", { name: /Insurance schedule · premium/ })
    .click();
  await expect(page.getByLabel("Source document", { exact: true })).toHaveValue(
    "insurance",
  );
});

test("synthetic browser stream stops on consent withdrawal", async ({
  page,
}) => {
  // Only expose the voice controls. The API and worker remain in replay.
  await page.route("**/api/v1/session", async (route) => {
    const response = await route.fetch();
    await route.fulfill({
      response,
      json: { ...(await response.json()), mode: "live" },
    });
  });
  let requests = 0;
  let release!: () => void;
  const delayed = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.route("**/voice", async (route) => {
    requests++;
    if (requests === 1) await delayed;
    await route.fulfill({ json: { text: "Synthetic unconfirmed draft" } });
  });
  await page.addInitScript(() => {
    Object.defineProperty(navigator, "mediaDevices", {
      value: {
        getUserMedia: async () => ({
          getTracks: () => [
            {
              stop() {
                document.body.dataset.stopped = "true";
              },
            },
          ],
        }),
      },
    });
    Object.defineProperty(window, "MediaRecorder", {
      value: class {
        static isTypeSupported() {
          return true;
        }
        state = "inactive";
        stream: MediaStream;
        mimeType = "audio/webm";
        ondataavailable?: (event: { data: Blob }) => void;
        onstop?: () => void;
        constructor(stream: MediaStream) {
          this.stream = stream;
        }
        start() {
          this.state = "recording";
        }
        stop() {
          this.state = "inactive";
          this.ondataavailable?.({ data: new Blob(["synthetic test"]) });
          this.onstop?.();
        }
      },
    });
  });
  await page.goto("/");
  await page.getByRole("button", { name: /Disputed charges/ }).click();
  await page.getByRole("button", { name: /Extract 6 pages/ }).click();
  await page.getByRole("button", { name: "Run investigation" }).click();
  await page.getByRole("button", { name: "Open as borrower" }).click();
  const consent = page.getByLabel(/I consent to Sarvam/);
  await consent.check();
  await page.getByRole("button", { name: /Record up to/ }).click();
  await expect(
    page.getByRole("button", { name: "Stop recording" }),
  ).toBeVisible();
  await consent.uncheck();
  await expect(page.locator("body")).toHaveAttribute("data-stopped", "true");
  await page.getByLabel("Borrower reply").fill("मैंने सहमति नहीं दी।");
  expect(requests).toBe(0);
  const reply = page.getByLabel("Borrower reply");
  await reply.clear();
  await consent.check();
  const record = page.getByRole("button", { name: /Record up to/ });
  const stop = page.getByRole("button", { name: "Stop recording" });
  await record.click();
  await stop.click();
  await expect.poll(() => requests).toBe(1);
  await consent.uncheck();
  const late = page.waitForResponse("**/voice");
  release();
  await late;
  await expect(reply).toHaveValue("");
  await consent.check();
  await record.click();
  await stop.click();
  await expect(reply).toHaveValue("Synthetic unconfirmed draft");
  await consent.uncheck();
  await expect(reply).toHaveValue("");
  await expect(reply).toBeEditable();
});
