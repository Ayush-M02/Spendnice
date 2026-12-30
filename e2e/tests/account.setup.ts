import { expect, test as setup } from "@playwright/test";

import { FULL_NAME, SIGNED_IN } from "./support";

/** One account for every signed-in test: the API limits sign-ups and sign-ins by address. */
setup("create an account and sign in", async ({ page }) => {
  const id = crypto.randomUUID();
  const credentials = {
    email: `e2e-${id}@example.com`,
    password: `shared ${id}`,
  };
  await page.goto("/sign-in");
  // From the page, so that the API's cross-site check sees the right origin.
  const status = await page.evaluate(
    async ([fullName, { email, password }]) => {
      const post = (path: string, body: object) =>
        fetch(`/api/v1/auth/${path}`, {
          method: "POST",
          headers: { "content-type": "application/json" },
          body: JSON.stringify(body),
        });
      await post("sign-up", { full_name: fullName, email, password });
      return (await post("sign-in", { email, password, keep_signed_in: true }))
        .status;
    },
    [FULL_NAME, credentials] as const,
  );
  expect(status).toBe(204);
  await page.context().storageState({ path: SIGNED_IN });
});
