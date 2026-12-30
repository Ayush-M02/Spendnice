import type { Page } from "@playwright/test";
import { expect, test } from "@playwright/test";

import { SIGNED_IN, watchForProblems } from "./support";

test.use({ storageState: SIGNED_IN });

/** Resolves once the page's live connection works. */
async function openLive(page: Page, path: string) {
  // Any of its sockets: React's development mode opens one and drops it before the real one.
  const live = new Promise<void>((resolve) => {
    page.on("websocket", (socket) => {
      if (socket.url().endsWith("/api/v1/live"))
        socket.on("framereceived", () => resolve());
    });
  });
  await page.goto(path);
  await live;
}

/** Add an expense through the API, and return a function that deletes it. */
async function addExpense(page: Page, rupees: number) {
  const id = await page.evaluate(async (amount) => {
    const response = await fetch("/api/v1/transactions", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        amount: String(amount),
        category_id: "food",
        date: "2026-12-01",
      }),
    });
    return ((await response.json()) as { id: string }).id;
  }, rupees);
  return () =>
    page.evaluate(async (transactionId) => {
      await fetch(`/api/v1/transactions/${transactionId}`, {
        method: "DELETE",
      });
    }, id);
}

test("an expense added on one device appears on another without clearing its form", async ({
  page: phone,
  browser,
}) => {
  const problems = watchForProblems(phone);
  const laptopContext = await browser.newContext({ storageState: SIGNED_IN });
  const laptop = await laptopContext.newPage();
  await laptop.goto("/wallet");
  // Rupee amounts no other test uses, sorted to the top, so the rows are this test's own.
  const first = 80_000 + Math.floor(Math.random() * 9_000);
  const deleteFirst = await addExpense(laptop, first);

  await openLive(phone, "/wallet");
  await phone.getByRole("button", { name: "Show transactions" }).click();
  await phone.getByLabel("Sort by").selectOption("largest");
  const shown = (rupees: number) => `−₹${rupees.toLocaleString("en-IN")}`;
  // Not by role: the dialog opened next hides the page from assistive technology.
  const rows = phone
    .locator("tbody tr")
    .filter({ hasText: new RegExp(`${shown(first)}|${shown(first + 1)}`) });
  await expect(rows).toHaveCount(1);
  await phone
    .getByRole("button", { name: "Add transaction", exact: true })
    .click();
  await phone.getByRole("menuitem", { name: "Manual entry" }).click();
  const amount = phone
    .getByRole("dialog", { name: "Add transaction" })
    .getByLabel("Amount");
  await amount.fill("123.45");

  const deleteSecond = await addExpense(laptop, first + 1);
  await expect(rows).toHaveCount(2);
  await expect(amount).toHaveValue("123.45");

  // Deleting counts as a change too, and leaves the account as it was found.
  await deleteSecond();
  await expect(rows).toHaveCount(1);
  await deleteFirst();
  await expect(rows).toHaveCount(0);
  await expect(amount).toHaveValue("123.45");
  expect(problems).toEqual([]);
  await laptopContext.close();
});
