import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

const PAGES = [
  { path: "/", heading: "Dashboard" },
  { path: "/live", heading: "Live" },
  { path: "/clips", heading: "Clips" },
  { path: "/queue", heading: "Publishing" },
  { path: "/channels", heading: "Streamers" },
  { path: "/discover", heading: "Discover" },
  { path: "/accounts", heading: "TikTok accounts" },
  { path: "/jobs", heading: "Jobs" },
  { path: "/settings/detection", heading: /Chat detection/ },
  { path: "/settings/moments", heading: /Finding moments/ },
  { path: "/settings/videos", heading: /GTA VI videos/ },
  { path: "/settings/publishing", heading: /Publishing/ },
  { path: "/settings/storage", heading: /Storage/ },
  { path: "/settings/system", heading: /System/ },
];

for (const scheme of ["light", "dark"] as const) {
  test.describe(`${scheme} theme`, () => {
    test.use({ colorScheme: scheme });

    for (const { path, heading } of PAGES) {
      test(`${path} renders and has no serious accessibility violations`, async ({ page }) => {
        await page.goto(path);
        await expect(page.getByRole("heading", { level: 1, name: heading })).toBeVisible();
        await page.waitForLoadState("networkidle");
        const { violations } = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"]).analyze();
        const serious = violations.filter((v) => v.impact === "serious" || v.impact === "critical");
        expect(serious.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(", ")}`)).toEqual([]);
      });
    }
  });
}

for (const scheme of ["light", "dark"] as const) {
  test(`a clip's detail page (with its video) has no serious accessibility violations (${scheme})`, async ({ browser }) => {
    const context = await browser.newContext({ colorScheme: scheme });
    const page = await context.newPage();
    await page.goto("/clips");
    await page.getByRole("link", { name: /AI score/ }).first().click();
    await expect(page.getByRole("button", { name: "Approve clip" })).toBeVisible();
    await expect(page.locator("video")).toBeVisible();
    const { violations } = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"]).analyze();
    const serious = violations.filter((v) => v.impact === "serious" || v.impact === "critical");
    expect(serious.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(", ")}`)).toEqual([]);
    await context.close();
  });
}

test("an unknown address shows the not-found page", async ({ page }) => {
  await page.goto("/nope");
  await expect(page.getByRole("heading", { level: 1 })).toContainText(/not found/i);
});

test("the phone layout keeps every page reachable from the bottom bar", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 800 });
  await page.goto("/");
  const nav = page.getByRole("navigation", { name: "Main navigation" });
  await nav.getByRole("link", { name: "TikTok accounts" }).scrollIntoViewIfNeeded();
  await nav.getByRole("link", { name: "TikTok accounts" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "TikTok accounts" })).toBeVisible();
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect(overflow).toBeLessThanOrEqual(0);
});
