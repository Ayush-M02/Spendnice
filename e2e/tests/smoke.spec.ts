import { expect, test } from "@playwright/test";

import { backgroundOf, DARK } from "./support";

test("follows the system theme by default", async ({ page }) => {
  await page.emulateMedia({ colorScheme: "dark" });
  await page.goto("/sign-in");
  expect(await backgroundOf(page)).toBe(DARK);
});

test("shows Continue with Google only when the API has it set up", async ({
  page,
}) => {
  const config = (await (await page.request.get("/api/v1/config")).json()) as {
    google_sign_in: boolean;
  };
  for (const path of ["/sign-in", "/sign-up"]) {
    await page.goto(path);
    await expect(
      page.getByRole("link", { name: "Continue with Google" }),
    ).toHaveCount(config.google_sign_in ? 1 : 0);
  }
  if (!config.google_sign_in) {
    expect((await page.request.get("/api/v1/auth/google/start")).status()).toBe(
      404,
    );
  }
});

test("sends security headers and a new CSP nonce each time", async ({
  request,
}) => {
  const [first, second] = [
    await request.get("/sign-in"),
    await request.get("/sign-in"),
  ];
  const nonce = /'nonce-([^']+)'/;
  const policy = first.headers()["content-security-policy"] ?? "";
  expect(policy).toContain("frame-ancestors 'none'");
  expect(policy.match(nonce)?.[1]).toBeTruthy();
  expect(policy).not.toBe(second.headers()["content-security-policy"]);
  expect(first.headers()).toMatchObject({
    "x-content-type-options": "nosniff",
    "referrer-policy": "strict-origin-when-cross-origin",
    "cross-origin-opener-policy": "same-origin",
  });
  expect(first.headers()["x-powered-by"]).toBeUndefined();
});
