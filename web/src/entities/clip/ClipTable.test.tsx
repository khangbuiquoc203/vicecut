import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import "@/shared/i18n";
import { InRouter } from "@/test/routing";

import type { Clip } from "./api";
import { ClipTable } from "./ClipTable";

const CLIP: Clip = {
  id: "m1", hook: "Pha cứu thua =)))", channel_name: "Anh Ba Gaming", status: "published", viral_score: 7,
  duration_s: 34, layout: "blur", created_at: null, media_url: "/m.mp4", thumbnail_url: null,
};

describe("ClipTable", () => {
  it("names each row by its hook and links it to the clip, keeping the tab", async () => {
    render(
      <InRouter>
        <ClipTable clips={[CLIP, { ...CLIP, id: "m2", hook: "", channel_name: "" }]} tab="published" />
      </InRouter>,
    );
    const table = await screen.findByRole("table", { name: "Clips" });
    expect(within(table).getAllByRole("columnheader").map((cell) => cell.textContent)).toEqual(["Hook", "Channel", "AI score", "Length", "Made", "Status"]);
    const row = within(table).getByRole("rowheader", { name: "Pha cứu thua =)))" });
    expect(within(row).getByRole("link")).toHaveAttribute("href", "/clips/m1?tab=published");
    expect(within(table).getAllByText("7/10")).toHaveLength(2);
    expect(within(table).getAllByText("0:34")).toHaveLength(2);
    expect(within(table).getAllByText("Published")).toHaveLength(2);
    expect(within(table).getAllByText("—").length).toBeGreaterThanOrEqual(3); // no hook, channel or date
  });
});
