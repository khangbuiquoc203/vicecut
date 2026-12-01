import { afterEach, describe, expect, it } from "vitest";

import { isPlainShortcut } from "./shortcuts";

function press(init: KeyboardEventInit, target: EventTarget = document.body): KeyboardEvent {
  const event = new KeyboardEvent("keydown", { key: "r", bubbles: true, ...init });
  Object.defineProperty(event, "target", { value: target });
  return event;
}

afterEach(() => {
  document.body.innerHTML = "";
});

describe("isPlainShortcut", () => {
  it("takes a plain key press", () => {
    expect(isPlainShortcut(press({}))).toBe(true);
  });

  it.each([{ ctrlKey: true }, { metaKey: true }, { altKey: true }, { repeat: true }])("ignores %o", (init) => {
    expect(isPlainShortcut(press(init))).toBe(false);
  });

  it("ignores keys typed into a field or an editable area", () => {
    const input = document.createElement("input");
    const select = document.createElement("select");
    const editable = document.createElement("div");
    editable.setAttribute("contenteditable", "true");
    const inner = document.createElement("span");
    editable.append(inner);
    document.body.append(input, select, editable);
    for (const target of [input, select, inner]) expect(isPlainShortcut(press({}, target))).toBe(false);
  });

  it("ignores keys while a dialog is open", () => {
    const dialog = document.createElement("div");
    dialog.setAttribute("role", "dialog");
    document.body.append(dialog);
    expect(isPlainShortcut(press({}))).toBe(false);
  });
});
