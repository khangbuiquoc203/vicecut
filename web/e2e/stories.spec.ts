import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

// Every story must be free of serious accessibility violations, in light and dark.
// Needs a built Storybook (`npm run build-storybook`), served by playwright.config.ts.

interface StoryIndex {
  entries: Record<string, { id: string; type: string; title: string }>;
}

function isStoryIndex(value: unknown): value is StoryIndex {
  return typeof value === "object" && value !== null && "entries" in value;
}

test("every story is accessible in both themes", async ({ page, request }) => {
  test.setTimeout(180_000); // one page load per story and theme: it grows with the number of stories
  const index: unknown = await (await request.get("/index.json")).json();
  if (!isStoryIndex(index)) throw new Error("storybook-static/index.json has an unexpected shape");
  const stories = Object.values(index.entries).filter((entry) => entry.type === "story");
  expect(stories.length).toBeGreaterThan(0);

  const problems: string[] = [];
  for (const theme of ["light", "dark"]) {
    for (const story of stories) {
      await page.goto(`/iframe.html?id=${story.id}&viewMode=story&globals=theme:${theme}`);
      await page.waitForSelector("#storybook-root > *, #storybook-docs > *", { timeout: 10_000 });
      const { violations } = await new AxeBuilder({ page })
        .withTags(["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"])
        .exclude("#storybook-root > style")
        .analyze();
      for (const v of violations.filter((x) => x.impact === "serious" || x.impact === "critical")) {
        problems.push(`${story.title} [${theme}] ${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(", ")}`);
      }
    }
  }
  expect(problems).toEqual([]);
});
