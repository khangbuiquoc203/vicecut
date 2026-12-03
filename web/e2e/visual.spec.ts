import { existsSync } from "node:fs";

import { expect, test, type Page } from "@playwright/test";

// Screenshots of the main screens compared with recorded ones, so a change that breaks a layout
// is caught. They run on a demo server of their own (nothing else changes its data) and hide what
// moves with the clock: dates, views per hour, running jobs. Fonts render differently on each
// system, so the recorded images are per platform; where none are recorded for this platform the
// test is skipped (record them with `npm run test:visual -- --update-snapshots`).

const SCREENS = [
  { name: "dashboard", path: "/" },
  { name: "clips", path: "/clips" },
  { name: "clips-table", path: "/clips?view=table" },
  { name: "clip", path: "first-clip" },
  { name: "discover", path: "/discover" },
  { name: "publishing", path: "/queue" },
  { name: "settings", path: "/settings/storage" },
  { name: "not-found", path: "/nowhere" },
] as const;

const LOOKS = [
  { name: "desktop-dark", scheme: "dark", size: { width: 1280, height: 800 } },
  { name: "desktop-light", scheme: "light", size: { width: 1280, height: 800 } },
  { name: "phone-dark", scheme: "dark", size: { width: 390, height: 844 } },
] as const;

/** What changes from one run to the next: covered before comparing. */
function moving(page: Page) {
  return [
    page.getByText(/\d{1,2}\/\d{1,2}, \d{1,2}:\d{2} [AP]M/),
    page.getByText(/[\d,]+\/h/),
    page.getByText(/\d+ (h|d) ago/),
    page.getByRole("region", { name: "Running now" }),
    page.getByRole("complementary", { name: "Running jobs" }),
    page.locator("video"),
  ];
}

async function open(page: Page, path: string) {
  if (path !== "first-clip") {
    await page.goto(path);
  } else {
    await page.goto("/clips");
    await page.locator("a[href^='/clips/']").first().click();
  }
  await page.waitForLoadState("networkidle");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
}

for (const look of LOOKS) {
  test.describe(look.name, () => {
    test.use({ colorScheme: look.scheme, viewport: look.size, reducedMotion: "reduce" });

    for (const screen of SCREENS) {
      test(screen.name, async ({ page }, testInfo) => {
        const file = `${screen.name}-${look.name}.png`;
        const recorded = existsSync(testInfo.snapshotPath(file));
        // Recorded only when asked (--update-snapshots); otherwise a platform without them skips.
        const recording = testInfo.config.updateSnapshots === "all" || testInfo.config.updateSnapshots === "changed";
        test.skip(!recorded && !recording, `no recorded screenshot for ${process.platform}`);
        await open(page, screen.path);
        await expect(page).toHaveScreenshot(file, { mask: moving(page), maxDiffPixelRatio: 0.02, animations: "disabled" });
      });
    }
  });
}
