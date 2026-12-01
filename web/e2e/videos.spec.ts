import { expect, test, type Page } from "@playwright/test";

// ADR 0008: GTA VI videos on the Discover page. The demo server keeps its state between tests, so
// each test acts on a video of its own.

const SHOTS = "test-results/screens/videos";

function videoCard(page: Page, title: RegExp) {
  return page.getByRole("region", { name: "GTA VI videos" }).getByRole("listitem").filter({ hasText: title });
}

test("Discover lists this week's GTA VI videos with their length, views and kind", async ({ page }) => {
  await page.goto("/discover");
  const card = videoCard(page, /lần đầu đặt chân tới Vice City/);
  await expect(card).toBeVisible();
  await expect(card.getByText("Live replay")).toBeVisible();
  await expect(card.getByText(/3:02:00 · 412,000 views/)).toBeVisible();
  await expect(videoCard(page, /phi vụ cướp ngân hàng/).getByText("Upload")).toBeVisible();
});

test("Scan starts a scan job and the video leaves the list", async ({ page }) => {
  await page.goto("/discover");
  const card = videoCard(page, /10 tiếng khám phá Leonida/);
  await card.getByRole("button", { name: "Scan" }).click();
  await expect(card).toBeHidden();
  await page.goto("/jobs");
  await expect(page.getByText(/Scan video · .*10 tiếng khám phá Leonida/).first()).toBeVisible();
});

test("Dismiss hides a video", async ({ page }) => {
  await page.goto("/discover");
  const card = videoCard(page, /phi vụ cướp ngân hàng/);
  await card.getByRole("button", { name: "Dismiss" }).click();
  await expect(card).toBeHidden();
});

test("Search now runs a search job and new videos appear", async ({ page }) => {
  await page.goto("/discover");
  await page.getByRole("button", { name: "Search now" }).click();
  await expect(page.getByText(/follow it on the Jobs page/)).toBeVisible();
  await expect(videoCard(page, /Thử lái mọi siêu xe/)).toBeVisible({ timeout: 20_000 });
  await page.goto("/jobs");
  await page.getByRole("tab", { name: "All jobs" }).click();
  await expect(page.getByText("Find GTA VI videos").first()).toBeVisible();
});

test("the video search has its own Settings tab", async ({ page }) => {
  await page.goto("/settings/videos");
  await expect(page.getByRole("heading", { level: 1, name: /GTA VI videos/ })).toBeVisible();
  await expect(page.getByText("Scan the best other videos automatically")).toBeVisible();
  await expect(page.getByText("Search terms")).toBeVisible();
});

for (const scheme of ["light", "dark"] as const) {
  for (const [name, viewport] of [
    ["desktop", { width: 1280, height: 900 }],
    ["phone", { width: 390, height: 844 }],
  ] as const) {
    test(`Discover screenshot (${scheme}, ${name})`, async ({ browser }) => {
      const context = await browser.newContext({ colorScheme: scheme, viewport });
      const page = await context.newPage();
      const problems: string[] = [];
      page.on("console", (message) => {
        if (message.type() === "error") problems.push(message.text());
      });
      await page.goto("/discover");
      await expect(page.getByRole("heading", { level: 2, name: "GTA VI videos" })).toBeVisible();
      await page.waitForLoadState("networkidle");
      await page.screenshot({ path: `${SHOTS}/discover-${scheme}-${name}.png`, fullPage: true });
      expect(problems).toEqual([]);
      await context.close();
    });
  }
}
