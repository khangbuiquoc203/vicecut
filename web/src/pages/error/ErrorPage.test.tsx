import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import "@/shared/i18n";
import { InRouter } from "@/test/routing";

import { ErrorPage } from "./ErrorPage";

describe("ErrorPage", () => {
  it("says what broke and offers a reload and the way home", async () => {
    const reload = vi.fn();
    vi.stubGlobal("location", { ...window.location, reload });
    render(
      <InRouter>
        <ErrorPage error={new Error("items is undefined")} />
      </InRouter>,
    );
    expect(await screen.findByRole("heading", { name: "This page stopped working" })).toBeInTheDocument();
    expect(screen.getByText("What went wrong: items is undefined")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Back to Dashboard" })).toHaveAttribute("href", "/");
    fireEvent.click(screen.getByRole("button", { name: "Reload the page" }));
    expect(reload).toHaveBeenCalled();
    vi.unstubAllGlobals();
  });
});
