import { expect, test } from "@playwright/test";

import { FULL_NAME, toast, watchForProblems } from "./support";

test("my data can be exported, then the account deleted for good", async ({
  page,
}, testInfo) => {
  // Its own account, never the shared one, and once per run: the API limits sign-ups by address.
  test.skip(testInfo.project.name !== "desktop");
  const problems = watchForProblems(page);
  const id = crypto.randomUUID();
  const email = `e2e-${id}@example.com`;
  const password = `delete ${id}`;

  await page.goto("/sign-in");
  // From the page, so that the API's cross-site check sees the right origin.
  const status = await page.evaluate(
    async ([fullName, credentials]) => {
      const post = (path: string, body: object) =>
        fetch(`/api/v1/auth/${path}`, {
          method: "POST",
          headers: { "content-type": "application/json" },
          body: JSON.stringify(body),
        });
      await post("sign-up", { full_name: fullName, ...credentials });
      return (await post("sign-in", { ...credentials, keep_signed_in: false }))
        .status;
    },
    [FULL_NAME, { email, password }] as const,
  );
  expect(status).toBe(204);

  await test.step("an empty Wallet View keeps its layout, at ₹0 and greyed", async () => {
    await page.goto("/wallet");
    await expect(
      page.getByText("Add your first transaction with Add transaction"),
    ).toBeVisible();
    await expect(
      page.getByRole("img", { name: "No spending in this period" }),
    ).toBeVisible();
    await expect(
      page.getByRole("heading", { name: "Emergency fund calculator" }),
    ).toBeVisible();
    await expect(page.getByText("0 recorded in all")).toBeVisible();
    // An earlier month opens the same way.
    await page.getByRole("link", { name: "Previous month" }).click();
    await expect(
      page.getByRole("img", { name: "No spending in this period" }),
    ).toBeVisible();
    await expect(page).toHaveURL(/[?&]m=\d{4}-\d{2}/);
    expect(problems).toEqual([]);
  });

  await test.step("export my data", async () => {
    await page.goto("/settings");
    await page.getByRole("button", { name: "Export", exact: true }).click();
    await page.getByLabel("Current password").fill(password);
    const download = page.waitForEvent("download");
    await page.getByRole("button", { name: "Download" }).click();
    expect((await download).suggestedFilename()).toMatch(
      /^spendnice-data-\d{4}-\d{2}-\d{2}\.zip$/,
    );
    await expect(toast(page, "Your data is downloading.")).toBeVisible();
    await page.getByRole("button", { name: "Dismiss" }).click();
    await expect(toast(page, "Your data is downloading.")).toBeHidden();
  });

  await test.step("delete the account, even when the live signal arrives first", async () => {
    // Holds the answer back, so that the live signal alone has to take the page to sign-in.
    let release = () => {};
    const released = new Promise<void>((resolve) => (release = resolve));
    await page.route("**/api/v1/auth/me", async (route) => {
      if (route.request().method() !== "DELETE") return route.fallback();
      const response = await route.fetch();
      await released;
      return route.fulfill({ response });
    });
    await page.getByRole("button", { name: "Delete account" }).click();
    const dialog = page.getByRole("dialog", { name: "Delete my account" });
    await dialog.getByLabel("Current password").fill(password);
    await dialog.getByLabel("Type DELETE to confirm").fill("DELETE");
    await dialog.getByRole("button", { name: "Delete my account" }).click();
    await expect(page).toHaveURL("/sign-in");
    release();
    await expect(toast(page, "Your account has been deleted.")).toBeVisible();
    // That one toast and nothing else, such as an error from the session ending first.
    await expect(
      page.getByRole("region", { name: /Notifications/ }).getByRole("listitem"),
    ).toHaveCount(1);
    expect((await page.request.get("/api/v1/auth/me")).status()).toBe(401);
  });

  await test.step("the old password no longer signs in", async () => {
    await page.getByLabel("Email").fill(email);
    await page.getByLabel("Password", { exact: true }).fill(password);
    await page.getByRole("button", { name: "Sign in" }).click();
    await expect(page.getByRole("alert").first()).toHaveText(
      "Email or password is incorrect.",
    );
  });

  expect(problems).toEqual([]);
});
