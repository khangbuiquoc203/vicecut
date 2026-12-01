import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { useState, type ReactNode } from "react";
import { afterAll, afterEach, beforeAll, describe, expect, it } from "vitest";

import type { FieldSpec, Settings } from "@/entities/settings";
import "@/shared/i18n";

import { FieldControl } from "./FieldControl";
import { HistoryDialog } from "./HistoryDialog";
import { ResetSectionButton } from "./ResetSectionButton";
import { useSettingsDraft } from "./useSettingsDraft";

function spec(path: string, kind: string, extra: Partial<FieldSpec> = {}): FieldSpec {
  const [section = "", name = ""] = path.split(".");
  return {
    path, section, name, kind, apply_level: "immediate", default: null, minimum: null, maximum: null, step: null,
    unit: null, choices: [], advanced: false, content_language: null, required: false, max_length: 200,
    max_items: 200, pattern: null, slider: false, ...extra,
  };
}

function Controlled({ field, initial }: { field: FieldSpec; initial: unknown }) {
  const [value, setValue] = useState<unknown>(initial);
  return (
    <>
      <label htmlFor="f">{field.path}</label>
      <FieldControl id="f" spec={field} value={value} onChange={setValue} invalid={false} describedBy="h" />
      <output data-testid="value">{JSON.stringify(value)}</output>
    </>
  );
}

const value = () => screen.getByTestId("value").textContent;

describe("FieldControl", () => {
  it("switch, select and slider", () => {
    const { unmount } = render(<Controlled field={spec("ai.subtitle_censor", "bool")} initial={false} />);
    fireEvent.click(screen.getByRole("switch"));
    expect(value()).toBe("true");
    unmount();
    const choice = render(<Controlled field={spec("render.layout", "enum", { choices: ["auto", "center_crop"] })} initial="auto" />);
    fireEvent.change(screen.getByRole("combobox"), { target: { value: "center_crop" } });
    expect(value()).toBe('"center_crop"');
    expect(screen.getByRole("option", { name: "Center crop" })).toBeInTheDocument();
    choice.unmount();
    render(<Controlled field={spec("ai.min_viral_score", "int", { slider: true, minimum: 0, maximum: 10, step: 1 })} initial={6} />);
    fireEvent.change(screen.getByRole("slider"), { target: { value: "8" } });
    expect(value()).toBe("8");
  });

  it("tags, text and multi-line text", () => {
    const tags = render(<Controlled field={spec("discovery.queries", "tags")} initial={["live gta"]} />);
    const input = screen.getByLabelText("discovery.queries");
    fireEvent.change(input, { target: { value: "trực tiếp" } });
    fireEvent.keyDown(input, { key: "Enter" });
    expect(value()).toBe('["live gta","trực tiếp"]');
    fireEvent.click(screen.getByRole("button", { name: "Remove live gta" }));
    fireEvent.keyDown(input, { key: "Backspace" });
    expect(value()).toBe("[]");
    tags.unmount();
    const text = render(<Controlled field={spec("ai.llm_model", "str")} initial="qwen" />);
    fireEvent.change(screen.getByLabelText("ai.llm_model"), { target: { value: "gemma3:12b" } });
    expect(value()).toBe('"gemma3:12b"');
    text.unmount();
    render(<Controlled field={spec("publishing.caption_template", "text")} initial={7} />);
    expect(screen.getByLabelText("publishing.caption_template")).toHaveValue("");
  });
});

const SAVED: Settings = { version: 3, preset: "balanced", values: { detection: { debounce_s: 45 } }, ignored_config_paths: [] };
const UPDATE = { settings: { ...SAVED, version: 4 }, changes: [], apply_level: null };
const requests: { url: string; ifMatch: string | null }[] = [];
const server = setupServer(
  http.get("*/api/v1/settings/history", () =>
    HttpResponse.json([
      { id: 9, version: 3, changed_paths: ["ai.min_viral_score"], created_at: "2026-11-22T10:00:00+00:00" },
      { id: 8, version: 2, changed_paths: ["detection.debounce_s"], created_at: "2026-11-22T09:00:00+00:00" },
    ]),
  ),
  http.post("*/api/v1/settings/history/8:revert", ({ request }) => {
    requests.push({ url: "revert 8", ifMatch: request.headers.get("If-Match") });
    return HttpResponse.json(UPDATE);
  }),
  http.post("*/api/v1/settings/detection:reset", ({ request }) => {
    requests.push({ url: "reset detection", ifMatch: request.headers.get("If-Match") });
    return HttpResponse.json(UPDATE);
  }),
);
beforeAll(() => server.listen({ onUnhandledRequest: "error" }));
afterEach(() => {
  server.resetHandlers();
  requests.length = 0;
});
afterAll(() => server.close());

function Actions() {
  const form = useSettingsDraft(SAVED, []);
  return (
    <>
      <HistoryDialog form={form} />
      <ResetSectionButton section="detection" form={form} />
    </>
  );
}

function wrap(children: ReactNode) {
  const client = new QueryClient({ defaultOptions: { mutations: { retry: false }, queries: { retry: false } } });
  render(<QueryClientProvider client={client}>{children}</QueryClientProvider>);
}

describe("history and reset", () => {
  it("restores an older version against the version on screen", async () => {
    wrap(<Actions />);
    fireEvent.click(screen.getByRole("button", { name: "History" }));
    const dialog = await screen.findByRole("dialog", { name: "Settings history" });
    expect(await within(dialog).findByText("Current")).toBeInTheDocument();
    fireEvent.click(within(dialog).getByRole("button", { name: "Restore" }));
    await waitFor(() => expect(requests).toEqual([{ url: "revert 8", ifMatch: '"3"' }]));
  });

  it("resets a section after confirmation", async () => {
    wrap(<Actions />);
    fireEvent.click(screen.getByRole("button", { name: "Reset to defaults" }));
    const dialog = await screen.findByRole("dialog", { name: "Reset Chat detection to defaults?" });
    fireEvent.click(within(dialog).getByRole("button", { name: "Reset" }));
    await waitFor(() => expect(requests).toEqual([{ url: "reset detection", ifMatch: '"3"' }]));
  });
});
