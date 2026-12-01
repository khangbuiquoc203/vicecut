import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import "@/shared/i18n";

import { ClipStatusBadge } from "./ClipStatusBadge";
import { clipStatusTone } from "./status";

describe("ClipStatusBadge", () => {
  it("shows the English label", () => {
    render(<ClipStatusBadge status="pending_review" />);
    expect(screen.getByText("Awaiting review")).toBeInTheDocument();
  });

  it("only highlights what needs action", () => {
    expect(clipStatusTone("rendered")).toBe("warning");
    expect(clipStatusTone("failed")).toBe("danger");
    expect(clipStatusTone("rejected")).toBe("neutral");
  });
});
