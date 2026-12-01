import AxeBuilder from "@axe-core/playwright";
import { expect, type Page, test } from "@playwright/test";

// Runs against its own demo server started with `--first-run`: it behaves like a new installation
// (ffmpeg "missing" until the second check, the AI model "missing" until it is "downloaded").
test.describe.configure({ mode: "serial" });

async function expectAccessible(page: Page) {
  const { violations } = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"]).analyze();
  const serious = violations.filter((v) => v.impact === "serious" || v.impact === "critical");
  expect(serious.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(", ")}`)).toEqual([]);
}

async function next(page: Page, name = "Continue") {
  await page.getByRole("button", { name, exact: true }).click();
}

test("a new installation opens the setup wizard", async ({ page }) => {
  await page.goto("/clips");
  await expect(page).toHaveURL(/\/setup$/);
  await expect(page.getByRole("heading", { level: 1, name: "Welcome" })).toBeVisible();
  await expect(page.getByRole("listitem").filter({ hasText: "Welcome" })).toHaveAttribute("aria-current", "step");
  await expectAccessible(page);
});

test("system check: a blocker stops you until it is fixed and checked again", async ({ page }) => {
  await page.goto("/setup");
  await next(page, "Get started");
  await expect(page.getByRole("heading", { level: 1, name: "System check" })).toBeVisible();
  await expect(page.getByText("ffmpeg was not found")).toBeVisible();
  await expect(page.getByText(/winget install Gyan.FFmpeg/)).toBeVisible();
  await expect(page.getByRole("button", { name: "Continue", exact: true })).toBeDisabled();
  await expect(page.getByText(/Fix the blocking items above/)).toBeVisible();
  await expectAccessible(page);

  await page.getByRole("button", { name: "Check again" }).click();
  await expect(page.getByText("ffmpeg version 7.1 (demo)")).toBeVisible();
  await expect(page.getByRole("button", { name: "Continue", exact: true })).toBeEnabled();
});

test("AI models: download the model with progress and apply the recommendation", async ({ page }) => {
  await page.goto("/setup");
  await expect(page.getByRole("heading", { level: 1, name: "System check" })).toBeVisible();
  await next(page);
  await expect(page.getByRole("heading", { level: 1, name: "AI models" })).toBeVisible();
  await expect(page.getByText(/16 CPU cores, 32 GB memory, NVIDIA GeForce RTX 4070/)).toBeVisible();
  await expectAccessible(page);

  const llm = page.getByRole("region", { name: "AI model (Ollama)" });
  await llm.getByRole("button", { name: "Download" }).click();
  await expect(llm.getByText("Ready")).toBeVisible({ timeout: 20_000 });

  await page.getByRole("button", { name: "Use the recommended settings" }).click();
  await expect(page.getByText(/Saved\./)).toBeVisible();
});

test("publishing: dry run is the default and the posting modes warn", async ({ page }) => {
  await page.goto("/setup");
  await expect(page.getByRole("heading", { level: 1, name: "AI models" })).toBeVisible();
  await next(page);
  await expect(page.getByRole("heading", { level: 1, name: "Publishing" })).toBeVisible();
  await expect(page.getByRole("radio", { name: "Save only (safe)" })).toBeChecked();
  await page.getByRole("radio", { name: /TikTok in a browser \(experimental\)/ }).click();
  await expect(page.getByText(/not verified by the maintainers/)).toBeVisible();
  await expectAccessible(page);
  await page.getByRole("radio", { name: "Save only (safe)" }).click();
  await expect(page.getByText(/not verified by the maintainers/)).toBeHidden();
});

test("streamers: add one and leave discovery on", async ({ page }) => {
  await page.goto("/setup");
  await expect(page.getByRole("heading", { level: 1, name: "Publishing" })).toBeVisible();
  await next(page);
  await expect(page.getByRole("heading", { level: 1, name: "Streamers" })).toBeVisible();
  await page.getByRole("button", { name: "Add streamer" }).click();
  await page.getByLabel("Channel link or @handle").fill("@wizard_streamer");
  await page.getByRole("button", { name: "Follow" }).click();
  await expect(page.getByText("@wizard_streamer")).toBeVisible();
  await expect(page.getByRole("switch", { name: /Find live streams automatically/ })).toBeVisible();
  await expectAccessible(page);
});

test("test run: scan a stream, finish, and the app opens", async ({ page }) => {
  test.setTimeout(90_000); // the demo scan has eleven stages and takes about 40 s
  await page.goto("/setup");
  await expect(page.getByRole("heading", { level: 1, name: "Streamers" })).toBeVisible();
  await next(page);
  await expect(page.getByRole("heading", { level: 1, name: "Test run" })).toBeVisible();
  await page.getByRole("button", { name: "Scan a video" }).click();
  await page.getByLabel("YouTube link").fill("https://www.youtube.com/watch?v=wizard12345");
  await page.getByRole("button", { name: "Start scan" }).click();
  await expect(page.getByText("Done")).toBeVisible({ timeout: 60_000 });
  await page.getByRole("button", { name: "Close" }).click();
  await expectAccessible(page);

  await page.getByRole("button", { name: "Finish setup" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Dashboard" })).toBeVisible();
  await page.goto("/clips");
  await expect(page).toHaveURL(/\/clips$/); // no longer sent back to the wizard
});

test("the wizard can be run again from Settings > System", async ({ page }) => {
  await page.goto("/settings/system");
  await expect(page.getByRole("heading", { name: "System health" })).toBeVisible();
  await page.getByRole("button", { name: "Run the setup wizard again" }).click();
  await expect(page).toHaveURL(/\/setup$/);
  await expect(page.getByRole("heading", { level: 1, name: "Welcome" })).toBeVisible();
});
