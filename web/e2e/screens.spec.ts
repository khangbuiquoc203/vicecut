import { expect, test } from "@playwright/test";

// The main screens: the clip library as a table, and moving through clips from the keyboard.

test("the clip library switches to a table, kept in the URL when coming back", async ({ page }) => {
  await page.goto("/clips");
  await page.getByRole("radio", { name: "Table" }).click();
  await expect(page).toHaveURL(/view=table/);
  const table = page.getByRole("table", { name: "Clips" });
  await expect(table.getByRole("columnheader", { name: "AI score" })).toBeVisible();
  await table.getByRole("rowheader").first().getByRole("link").click();
  await expect(page).toHaveURL(/\/clips\/[^/?]+/);
  await page.goBack();
  await expect(page.getByRole("table", { name: "Clips" })).toBeVisible();
});

test("on a clip, N opens the next one and the player keys stay with the page", async ({ page }) => {
  await page.goto("/clips");
  await page.locator("a[href^='/clips/']").first().click();
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  const first = page.url();
  await page.keyboard.press("n");
  await expect(page).not.toHaveURL(first);
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
});
