import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

// The app shell: theme, command palette, keyboard shortcuts and the phone's bottom bar.

test.describe("with nothing stored", () => {
  test.use({ storageState: { cookies: [], origins: [] }, colorScheme: "light" });

  test("Studio is dark by default, and the theme menu switches and remembers", async ({ page }) => {
    await page.goto("/");
    await expect(page.locator("html")).toHaveClass(/dark/);
    await page.getByRole("button", { name: "Theme: Dark" }).click();
    await page.getByRole("menuitemradio", { name: "Light" }).click();
    await expect(page.locator("html")).toHaveClass(/light/);
    await page.reload();
    await expect(page.getByRole("button", { name: "Theme: Light" })).toBeVisible();
    await expect(page.locator("html")).toHaveClass(/light/);
  });
});

test("Ctrl+K jumps to a page and the tab title follows", async ({ page }) => {
  await page.goto("/");
  await expect(page).toHaveTitle("Dashboard · ViceCut");
  await page.keyboard.press("Control+k");
  const palette = page.getByRole("dialog", { name: "Search and jump" });
  await expect(palette).toBeVisible();
  const found = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa"]).analyze();
  expect(found.violations.filter((v) => v.impact === "serious" || v.impact === "critical").map((v) => v.id)).toEqual([]);
  await palette.getByRole("combobox").fill("publish");
  await expect(palette.getByRole("option", { name: /Publishing/ })).toHaveAttribute("aria-selected", "true");
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/\/queue$/);
  await expect(page).toHaveTitle("Publishing · ViceCut");
});

test("a YouTube link pasted in the palette starts a scan and opens its job", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: /Search/ }).click();
  await page.getByRole("combobox").fill("https://www.youtube.com/watch?v=shell123456");
  await page.getByRole("option", { name: /Scan this video/ }).click();
  await expect(page).toHaveURL(/\/jobs\?job=/);
  await expect(page.getByRole("region", { name: /Details of Scan video/ })).toBeVisible();
  await page.getByRole("button", { name: "Cancel job" }).click();
});

test("? lists the shortcuts and g then a letter changes page", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1, name: "Dashboard" })).toBeVisible();
  await page.keyboard.press("Shift+?");
  const list = page.getByRole("dialog", { name: "Keyboard shortcuts" });
  await expect(list).toContainText("Go to Settings");
  await page.keyboard.press("Escape");
  await expect(list).toBeHidden(); // single keys wait until no dialog is open
  await page.keyboard.press("g");
  await page.keyboard.press("j");
  await expect(page).toHaveURL(/\/jobs$/);
});

test("on a phone the bottom bar has four pages and More for the rest", async ({ browser }) => {
  const context = await browser.newContext({ viewport: { width: 390, height: 844 } });
  const page = await context.newPage();
  await page.goto("/");
  const bar = page.getByRole("navigation", { name: "Main navigation" });
  await expect(bar.getByRole("link")).toHaveCount(4);
  await bar.getByRole("button", { name: "More" }).click();
  await page.getByRole("menuitem", { name: "Settings" }).click();
  await expect(page).toHaveURL(/\/settings/);
  await context.close();
});
