import { describe, expect, it } from "vitest";

import { accountStatusTone, loginCommand } from "./status";

describe("accountStatusTone", () => {
  it("is calm when signed in and a warning otherwise", () => {
    expect(accountStatusTone("connected")).toBe("success");
    expect(accountStatusTone("needs_login")).toBe("warning");
  });
});

describe("loginCommand", () => {
  it("points browser accounts at tiktok-login and official ones at tiktok-auth", () => {
    expect(loginCommand({ name: "main", method: "browser" })).toBe("vicecut tiktok-login main");
    expect(loginCommand({ name: "api", method: "official" })).toBe("vicecut tiktok-auth api");
  });
});
