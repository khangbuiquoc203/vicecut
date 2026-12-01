import { expect, test } from "@playwright/test";

// The demo server keeps its state between tests, so each flow uses names of its own.

test("add a streamer by handle", async ({ page }) => {
  await page.goto("/channels");
  await page.getByRole("button", { name: "Add streamer" }).click();
  await page.getByLabel("Channel link or @handle").fill("@e2e_streamer");
  await page.getByRole("button", { name: "Follow" }).click();
  await expect(page.getByRole("dialog")).toBeHidden();
  await expect(page.getByText("@e2e_streamer")).toBeVisible();
});

test("pausing a streamer is reflected at once", async ({ page }) => {
  await page.goto("/channels");
  const row = page.getByRole("row", { name: /e2e_streamer/ });
  await row.getByRole("button", { name: "Pause" }).click();
  await expect(row.getByText("Paused")).toBeVisible();
  await row.getByRole("button", { name: "Resume" }).click();
  await expect(row.getByText("Following")).toBeVisible();
});

test("Discover: following a suggestion moves it to Streamers", async ({ page }) => {
  await page.goto("/discover");
  const card = page.getByRole("listitem").filter({ hasText: "Sóc Nâu Plays" });
  await expect(card.getByText(/Live with 1,250 viewers/)).toBeVisible();
  await card.getByRole("button", { name: "Follow" }).click();
  await expect(page.getByText("Sóc Nâu Plays")).toBeHidden();
  await page.goto("/channels");
  await expect(page.getByText("Sóc Nâu Plays")).toBeVisible();
});

test("Discover: ignoring a suggestion removes it from the list", async ({ page }) => {
  await page.goto("/discover");
  const card = page.getByRole("listitem").filter({ hasText: "Chú Tư Bình Luận" });
  await card.getByRole("button", { name: "Not now" }).click();
  await expect(page.getByText("Chú Tư Bình Luận")).toBeHidden();
});

test("Live shows the sessions being recorded", async ({ page }) => {
  await page.goto("/live");
  await expect(page.getByText("Mèo Lười Gaming")).toBeVisible();
  await expect(page.getByText("Discovered")).toBeVisible();
  await expect(page.getByText("2,400")).toBeVisible();
});

test("add a TikTok account and see how to sign it in", async ({ page }) => {
  await page.goto("/accounts");
  await page.getByRole("button", { name: "Add account" }).click();
  await page.getByLabel("Account name").fill("backup");
  await page.getByRole("dialog").getByRole("button", { name: "Add account" }).click();
  await expect(page.getByText("vicecut tiktok-login backup")).toBeVisible();
  await expect(page.getByText("Needs sign-in")).toBeVisible();
});

test("a bad account name is explained", async ({ page }) => {
  await page.goto("/accounts");
  await page.getByRole("button", { name: "Add account" }).click();
  await page.getByLabel("Account name").fill("../evil");
  await page.getByRole("dialog").getByRole("button", { name: "Add account" }).click();
  await expect(page.getByRole("dialog").getByText(/account name must be/)).toBeVisible();
});

test("review a clip, edit its caption and approve it", async ({ page }) => {
  await page.goto("/clips");
  await page.getByRole("link", { name: /AI score/ }).first().click();
  await expect(page.getByRole("button", { name: "Approve clip" })).toBeVisible();
  await page.getByRole("button", { name: "Edit" }).click();
  await page.getByLabel("Caption").fill("Caption từ bài test E2E");
  await page.getByRole("button", { name: "Save" }).click();
  await expect(page.getByText("Caption updated.")).toBeVisible();
  await page.getByRole("button", { name: "Approve clip" }).click();
  await expect(page.getByText("Approved. The clip has been added to the publishing queue.")).toBeVisible();
});

test("scan a video and follow the job to the end", async ({ page }) => {
  await page.goto("/clips");
  await page.getByRole("button", { name: "Scan a video" }).click();
  await page.getByLabel("YouTube link").fill("https://www.youtube.com/watch?v=e2e12345678");
  await page.getByRole("button", { name: "Start scan" }).click();
  await expect(page.getByText("Scan started.")).toBeVisible();
  await page.goto("/jobs");
  await expect(page.getByText("Done").first()).toBeVisible({ timeout: 45_000 });
});

test("change a setting, save it, and see it stick after a reload", async ({ page }) => {
  await page.goto("/settings/ai");
  const field = page.getByLabel("AI score a clip should reach");
  await field.fill("8");
  await expect(page.getByText("1 unsaved change")).toBeVisible();
  await page.locator('button[aria-keyshortcuts="Control+S Meta+S"]').click();
  await expect(page.getByText("1 unsaved change")).toBeHidden();
  await page.reload();
  await expect(page.getByLabel("AI score a clip should reach")).toHaveValue("8");
});

test("Settings: leaving with unsaved changes asks first", async ({ page }) => {
  await page.goto("/settings/live");
  await page.getByLabel("Streams recorded at once").fill("3");
  await page.getByRole("link", { name: "Clips" }).click();
  await expect(page.getByRole("dialog")).toBeVisible();
});

test("the clip library tab is kept: open a clip, go back, still on the same tab", async ({ page }) => {
  await page.goto("/clips");
  await page.getByRole("tab", { name: "All" }).click();
  await expect(page).toHaveURL(/\/clips\?tab=all$/);
  await page.getByRole("link", { name: /AI score/ }).first().click();
  await expect(page.getByRole("link", { name: "Next clip" })).toBeVisible();
  await page.getByRole("link", { name: "Back to All" }).click();
  await expect(page.getByRole("tab", { name: "All" })).toHaveAttribute("aria-selected", "true");
  await page.goBack();
  await page.goBack();
  await expect(page.getByRole("tab", { name: "All" })).toHaveAttribute("aria-selected", "true");
});

test("Ctrl+R on a clip reloads the page and does not reject the clip", async ({ page }) => {
  await page.goto("/clips");
  await page.getByRole("link", { name: /AI score/ }).first().click();
  const url = page.url();
  await expect(page.getByRole("button", { name: "Approve clip" })).toBeEnabled();
  await page.keyboard.press("Control+r");
  await page.waitForURL(url);
  await expect(page.getByRole("button", { name: "Approve clip" })).toBeEnabled();
  await expect(page.getByText("Clip rejected.")).toBeHidden();
});

test("pause posting from the Publishing page, see it on the dashboard, then resume", async ({ page }) => {
  await page.goto("/queue");
  await page.getByRole("button", { name: "Pause posting" }).click();
  await expect(page.getByText(/Posting is paused\. Approved clips wait here/)).toBeVisible();
  await page.goto("/");
  await expect(page.getByText("Posting is paused: approved clips are waiting")).toBeVisible();
  await page.goto("/settings/publishing");
  await expect(page.getByRole("switch", { name: /Pause posting/ })).toBeChecked();
  await page.goto("/queue");
  await page.getByRole("button", { name: "Resume posting" }).click();
  await expect(page.getByText(/Posting is paused/)).toBeHidden();
});

test("Settings > Storage shows the data folder against the limit and cleans up", async ({ page }) => {
  await page.goto("/settings/storage");
  await expect(page.getByRole("region", { name: "Data folder" }).getByText(/of 50\.0 GB used/)).toBeVisible();
  await expect(page.getByRole("spinbutton", { name: /Storage limit/ })).toHaveValue("50");
  await page.getByRole("button", { name: "Clean up now" }).click();
  await expect(page.getByText("Nothing to delete: every file left is still needed.")).toBeVisible();
});
