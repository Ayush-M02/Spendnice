import { expect, test } from "@playwright/test";

import { expectNoSidewaysScroll, SIGNED_IN, watchForProblems } from "./support";

test.use({ storageState: SIGNED_IN });

const SHORT_MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(
  " ",
);

test("the emergency fund saves itself and comes back after a reload", async ({
  page,
}) => {
  const problems = watchForProblems(page);
  await page.goto("/wallet");
  // At least one transaction, so Wallet View shows its cards rather than the empty state.
  const added = await page.evaluate(async () => {
    const today = new Date().toLocaleDateString("en-CA", {
      timeZone: "Asia/Kolkata",
    });
    const response = await fetch("/api/v1/transactions", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ amount: "90", category_id: "food", date: today }),
    });
    return response.status;
  });
  expect(added).toBe(201);
  await page.reload();

  const card = page.locator("section", {
    has: page.getByRole("heading", { name: "Emergency fund calculator" }),
  });
  // Both projects share the account, so both type the same values.
  await card.getByLabel("Monthly essentials").fill("30,000");
  await card.getByLabel("Target months").selectOption("6");
  await card.getByLabel("Current savings").fill("90,000");
  await card.getByLabel("Monthly contribution").fill("10,000");
  const saved = page.waitForResponse(
    (response) =>
      response.request().method() === "PUT" &&
      response.url().endsWith("/emergency-fund"),
  );
  // Leaving the field saves at once.
  await card.getByLabel("Monthly contribution").press("Tab");
  expect((await saved).status()).toBe(200);
  await expectNoSidewaysScroll(page);

  await page.reload();
  await expect(card.getByLabel("Monthly essentials")).toHaveValue("30000");
  await expect(card.getByLabel("Current savings")).toHaveValue("90000");
  await expect(card.getByLabel("Monthly contribution")).toHaveValue("10000");
  await expect(
    card.getByRole("img", { name: "3.0 of 6 months covered" }),
  ).toBeVisible();
  await expect(card.getByText("₹1,80,000")).toBeVisible();
  await expect(card.getByText("Building well")).toBeVisible();
  const goal = await page.evaluate(async () => {
    const response = await fetch("/api/v1/emergency-fund");
    return ((await response.json()) as { result: { goal_month: string } })
      .result.goal_month;
  });
  const [year, month] = goal.split("-");
  await expect(
    card.getByText(`${SHORT_MONTHS[Number(month) - 1]} ${year}`),
  ).toBeVisible();
  expect(problems).toEqual([]);
});
