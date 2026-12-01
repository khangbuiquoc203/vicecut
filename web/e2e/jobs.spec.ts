import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

// A scan on the demo server walks through every stage with invented figures. These tests follow it
// on the Jobs page, check the page while it runs (several stages, downloading, rendering), look for
// console errors and accessibility problems, and keep screenshots in ../out/verify/jobs.
const SHOTS = "../out/verify/jobs";

const SCENARIOS = [
  { name: "desktop-light", scheme: "light", size: { width: 1440, height: 1000 } },
  { name: "desktop-dark", scheme: "dark", size: { width: 1440, height: 1000 } },
  { name: "phone-light", scheme: "light", size: { width: 390, height: 844 } },
  { name: "phone-dark", scheme: "dark", size: { width: 390, height: 844 } },
] as const;

function watchConsole(page: Page): string[] {
  const problems: string[] = [];
  page.on("console", (message) => {
    if (message.type() === "error") problems.push(message.text());
  });
  page.on("pageerror", (error) => problems.push(error.message));
  return problems;
}

async function startScan(page: Page) {
  await page.goto("/jobs");
  await page.getByRole("button", { name: "Scan a video" }).first().click(); // the page action comes first
  await page.getByLabel("YouTube link").fill("https://www.youtube.com/watch?v=jobs1234567");
  await page.getByRole("button", { name: "Start scan" }).click();
  await expect(page.getByText("Scan job created. Follow its progress on the Jobs page.")).toBeVisible();
  await page.keyboard.press("Escape");
}

for (const scenario of SCENARIOS) {
  test(`Jobs page follows a running scan (${scenario.name})`, async ({ browser }) => {
    test.setTimeout(90_000);
    const context = await browser.newContext({ colorScheme: scenario.scheme, viewport: scenario.size });
    const page = await context.newPage();
    const problems = watchConsole(page);
    await startScan(page);

    const panel = page.getByRole("region", { name: /Details of Scan video/ });
    const stages = panel.getByRole("list", { name: "Stages" });
    await expect(stages.getByRole("listitem")).toHaveCount(12);
    await expect(panel.getByRole("button", { name: "Cancel job" })).toBeVisible();

    // Downloading: a sentence, "Clip n of N" and the megabytes with the speed.
    const downloading = stages.getByRole("listitem").filter({ hasText: "Downloading regions" });
    await expect(downloading.getByText(/Clip \d of 4 · [\d.]+ \/ 38\.2 MB · 6\.1 MB\/s/)).toBeVisible({
      timeout: 30_000,
    });
    await expect(panel.getByText(/Elapsed/)).toBeVisible();
    await page.screenshot({ path: `${SHOTS}/${scenario.name}-downloading.png`, fullPage: true });
    const found = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"]).analyze();
    const serious = found.violations.filter((v) => v.impact === "serious" || v.impact === "critical");
    expect(serious.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(", ")}`)).toEqual([]);

    // Rendering: figures in video time and the speed of ffmpeg.
    const rendering = stages.getByRole("listitem").filter({ hasText: "Rendering" });
    await expect(rendering.getByText(/of video · [\d.]+× real time/)).toBeVisible({ timeout: 30_000 });
    await page.screenshot({ path: `${SHOTS}/${scenario.name}-rendering.png`, fullPage: true });

    // The moments list and the job's log fill in as it goes.
    await expect(panel.getByRole("list", { name: "Moments" }).getByRole("listitem")).toHaveCount(4);
    await expect(panel.getByRole("log").getByText(/Downloading region around/).first()).toBeVisible();

    await panel.getByRole("button", { name: "Cancel job" }).click();
    await expect(panel.getByText("You cancelled this job.")).toBeVisible({ timeout: 15_000 });
    await page.screenshot({ path: `${SHOTS}/${scenario.name}-cancelled.png`, fullPage: true });
    expect(problems).toEqual([]);
    await context.close();
  });
}

test("a finished scan lists its clips and the moment the AI rejected", async ({ page }) => {
  test.setTimeout(90_000);
  const problems = watchConsole(page);
  await startScan(page);
  const panel = page.getByRole("region", { name: /Details of Scan video/ });
  await expect(panel.getByText("3 clips from 4 moments (demo)")).toBeVisible({ timeout: 60_000 });
  const moments = panel.getByRole("list", { name: "Moments" }).getByRole("listitem");
  await expect(moments.filter({ hasText: "Clip ready" })).toHaveCount(3);
  const rejected = moments.filter({ hasText: "Rejected" });
  await expect(rejected).toContainText("score 4: Lacks context for a new viewer");
  await expect(panel.getByText(/left/)).toBeHidden();
  await expect(panel.getByRole("log").getByText(/rejected by AI: score 4: Lacks context/)).toBeVisible();
  await page.screenshot({ path: `${SHOTS}/desktop-finished.png`, fullPage: true });
  expect(problems).toEqual([]);
});

test("the dashboard and a corner card show what a running job is doing", async ({ page }) => {
  test.setTimeout(60_000);
  await startScan(page);
  await page.goto("/");
  const running = page.getByRole("region", { name: "Running now" });
  await expect(running).toBeVisible();
  await expect(running.getByText(/Downloading|Transcribing|Reading|Rendering|Asking|Video/).first()).toBeVisible();
  await expect(page.getByRole("complementary", { name: "Running jobs" })).toBeVisible();
  await page.getByRole("complementary", { name: "Running jobs" }).getByRole("link", { name: "Details" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Jobs" })).toBeVisible();
  await expect(page.getByRole("complementary", { name: "Running jobs" })).toBeHidden();
  await page.getByRole("region", { name: /Details of Scan video/ }).getByRole("button", { name: "Cancel job" }).click();
});

test("the Live page shows chat speed and buffer size", async ({ page }) => {
  await page.goto("/live");
  const first = page.getByRole("listitem").first();
  await expect(first.getByText("Chat / min")).toBeVisible();
  await expect(first.getByText("Buffer")).toBeVisible();
  await expect(first.getByText(/\d+\.\d MB/)).toBeVisible();
});
