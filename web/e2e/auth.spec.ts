import { expect, test } from "@playwright/test";

// Runs against its own demo server (it turns the password on). Steps share that server's state.
test.describe.configure({ mode: "serial" });

const PASSWORD = "e2e-password-123";

test("Studio starts open and offers to set a password", async ({ page }) => {
  await page.goto("/settings/system");
  await expect(page.getByRole("heading", { name: "Password" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Sign out" })).toBeHidden();
});

test("setting a password puts a sign-in page in front of the app", async ({ page }) => {
  await page.goto("/settings/system");
  await page.getByLabel("New password (8+ characters)").fill(PASSWORD);
  await page.getByLabel("Repeat the new password").fill(PASSWORD);
  await page.getByRole("button", { name: "Set password" }).click();
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
});

test("a wrong password is refused, the right one lets you in and out", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Password").fill("not the password");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByText("wrong password")).toBeVisible();

  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Dashboard" })).toBeVisible();

  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
});

test("the API refuses anonymous requests and state changes without the CSRF header", async ({ page, request }) => {
  expect((await request.get("/api/v1/engine")).status()).toBe(401);
  await page.goto("/");
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Dashboard" })).toBeVisible();
  const forged = await page.request.post("/api/v1/engine:start");
  expect(forged.status()).toBe(403);
});

test("the engine toggle works while signed in (the SPA sends the CSRF header)", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Sign in" }).click();
  await page.getByRole("button", { name: "Start engine" }).click();
  await expect(page.getByText("Engine: Running")).toBeVisible();
});
