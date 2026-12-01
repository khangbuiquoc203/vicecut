import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import {
  createMemoryHistory,
  createRootRoute,
  createRoute,
  createRouter,
  Link,
  Outlet,
  RouterProvider,
} from "@tanstack/react-router";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, describe, expect, it } from "vitest";

import type { FieldSpec, Preset, Settings } from "@/entities/settings";
import "@/shared/i18n";

import { ConflictDialog } from "./ConflictDialog";
import { LeaveGuard } from "./LeaveGuard";
import { PresetPicker } from "./PresetPicker";
import { RestartBanner } from "./RestartBanner";
import { SaveBar } from "./SaveBar";
import { SectionForm } from "./SectionForm";
import { useSettingsDraft } from "./useSettingsDraft";

function field(path: string, extra: Partial<FieldSpec> = {}): FieldSpec {
  const [section = "", name = ""] = path.split(".");
  return {
    path, section, name, kind: "float", apply_level: "new_sessions", default: 0, minimum: 0, maximum: 1000,
    step: 1, unit: "s", choices: [], advanced: false, content_language: null, required: false,
    max_length: 200, max_items: 200, pattern: null, slider: false, ...extra,
  };
}

const FIELDS: FieldSpec[] = [
  field("detection.debounce_s"),
  field("detection.ratio_small_channel"),
  field("detection.min_chat_score", { apply_level: "immediate" }),
  field("live.segment_s", { kind: "int", apply_level: "engine_restart" }),
];
const PRESETS: Preset[] = [
  { name: "balanced", values: { debounce_s: 45, ratio_small_channel: 3, min_chat_score: 0.45 } },
  { name: "aggressive", values: { debounce_s: 30, ratio_small_channel: 2.4, min_chat_score: 0.35 } },
];
const SAVED: Settings = {
  version: 1,
  preset: "balanced",
  values: { detection: { debounce_s: 45, ratio_small_channel: 3, min_chat_score: 0.45 }, live: { segment_s: 10 } },
  ignored_config_paths: [],
};

const patches: { body: unknown; ifMatch: string | null }[] = [];
let patchReply: () => Response = () => HttpResponse.json({});
const server = setupServer(
  http.patch("*/api/v1/settings", async ({ request }) => {
    patches.push({ body: await request.json(), ifMatch: request.headers.get("If-Match") });
    return patchReply();
  }),
  http.post("*/api/v1/engine:restart", () => HttpResponse.json({ state: "running", detail: "" })),
);

beforeAll(() => server.listen({ onUnhandledRequest: "error" }));
afterEach(() => {
  server.resetHandlers();
  patches.length = 0;
});
afterAll(() => server.close());

function Harness({ section }: { section: string }) {
  const form = useSettingsDraft(SAVED, FIELDS);
  return (
    <>
      <RestartBanner form={form} />
      {section === "detection" ? <PresetPicker form={form} presets={PRESETS} /> : null}
      <SectionForm section={section} fields={FIELDS.filter((f) => f.section === section)} form={form} />
      <SaveBar form={form} />
      <ConflictDialog form={form} />
      <LeaveGuard form={form} />
      <Link to="/clips">Go to clips</Link>
    </>
  );
}

function renderSettings(section = "detection") {
  const rootRoute = createRootRoute({ component: Outlet });
  const routes = [
    createRoute({ getParentRoute: () => rootRoute, path: "/settings", component: () => <Harness section={section} /> }),
    createRoute({ getParentRoute: () => rootRoute, path: "/clips", component: () => <p>Clips page</p> }),
  ];
  const router = createRouter({
    routeTree: rootRoute.addChildren(routes),
    history: createMemoryHistory({ initialEntries: ["/settings"] }),
  });
  const client = new QueryClient({ defaultOptions: { mutations: { retry: false } } });
  render(
    <QueryClientProvider client={client}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
}

function update(settings: Settings, changes: { path: string; apply_level: string }[]) {
  const full = changes.map((c) => ({ ...c, old: null, new: null }));
  return HttpResponse.json({ settings, changes: full, apply_level: changes[0]?.apply_level ?? null });
}

describe("edit settings", () => {
  it("tracks unsaved changes, discards them, and saves with If-Match", async () => {
    renderSettings();
    const debounce = await screen.findByLabelText("Gap between moments");
    fireEvent.change(debounce, { target: { value: "50" } });
    expect(screen.getByText("1 unsaved change")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Discard" }));
    expect(screen.queryByText("1 unsaved change")).not.toBeInTheDocument();
    expect(screen.getByLabelText("Gap between moments")).toHaveValue(45);
    patchReply = () => update({ ...SAVED, version: 2 }, [{ path: "detection.debounce_s", apply_level: "new_sessions" }]);
    fireEvent.change(screen.getByLabelText("Gap between moments"), { target: { value: "50" } });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    await waitFor(() => expect(screen.queryByText("1 unsaved change")).not.toBeInTheDocument());
    expect(patches).toEqual([{ body: { detection: { debounce_s: 50 } }, ifMatch: '"1"' }]);
  });

  it("switches the preset to Custom when a knob is edited, and back when a preset is picked", async () => {
    renderSettings();
    expect(await screen.findByRole("radio", { name: "Balanced" })).toHaveAttribute("aria-checked", "true");
    fireEvent.change(screen.getByLabelText("Gap between moments"), { target: { value: "50" } });
    expect(screen.getByRole("radio", { name: "Custom" })).toHaveAttribute("aria-checked", "true");
    fireEvent.click(screen.getByRole("radio", { name: "Aggressive" }));
    expect(screen.getByRole("radio", { name: "Aggressive" })).toHaveAttribute("aria-checked", "true");
    expect(screen.getByText("3 unsaved changes")).toBeInTheDocument();
  });

  it("shows 422 errors under their fields", async () => {
    patchReply = () =>
      HttpResponse.json(
        { detail: "invalid", code: "invalid_request", errors: [{ path: "detection.debounce_s", code: "too_large", message: "must be at most 600" }] },
        { status: 422 },
      );
    renderSettings();
    fireEvent.change(await screen.findByLabelText("Gap between moments"), { target: { value: "900" } });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    expect(await screen.findByText("must be at most 600")).toBeInTheDocument();
    expect(screen.getByLabelText("Gap between moments")).toHaveAttribute("aria-invalid", "true");
  });

  it("opens the conflict dialog on 412 and reviews the differences", async () => {
    patchReply = () => HttpResponse.json({ detail: "stale", code: "version_conflict" }, { status: 412 });
    renderSettings();
    fireEvent.change(await screen.findByLabelText("Gap between moments"), { target: { value: "50" } });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    const dialog = await screen.findByRole("dialog", { name: "Settings were changed elsewhere" });
    fireEvent.click(within(dialog).getByRole("button", { name: "Review" }));
    expect(within(dialog).getByText("50")).toBeInTheDocument();
    fireEvent.click(within(dialog).getByRole("button", { name: "Reload (discard mine)" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
  });

  it("confirms restart-level changes, then offers to restart the engine", async () => {
    patchReply = () => update({ ...SAVED, version: 2 }, [{ path: "live.segment_s", apply_level: "engine_restart" }]);
    renderSettings("live");
    fireEvent.change(await screen.findByLabelText("Recording segment length"), { target: { value: "6" } });
    fireEvent.click(screen.getByRole("button", { name: "Save" }));
    const confirm = await screen.findByRole("dialog", { name: "Save changes that need an engine restart?" });
    fireEvent.click(within(confirm).getByRole("button", { name: "Save" }));
    expect(await screen.findByText("Restart the engine to apply 1 change.")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Restart engine" }));
    await waitFor(() => expect(screen.queryByText("Restart the engine to apply 1 change.")).not.toBeInTheDocument());
  });

  it("asks before leaving with unsaved changes", async () => {
    renderSettings();
    fireEvent.change(await screen.findByLabelText("Gap between moments"), { target: { value: "50" } });
    await act(async () => {
      fireEvent.click(screen.getByRole("link", { name: "Go to clips" }));
    });
    const dialog = await screen.findByRole("dialog", { name: "Leave without saving?" });
    fireEvent.click(within(dialog).getByRole("button", { name: "Stay" }));
    expect(screen.queryByText("Clips page")).not.toBeInTheDocument();
    const link = await screen.findByRole("link", { name: "Go to clips" });
    await act(async () => {
      fireEvent.click(link);
    });
    fireEvent.click(within(await screen.findByRole("dialog")).getByRole("button", { name: "Leave and discard" }));
    expect(await screen.findByText("Clips page")).toBeInTheDocument();
  });
});
