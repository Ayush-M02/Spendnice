import { readFile } from "node:fs/promises";

import type { Page } from "@playwright/test";
import { expect, test } from "@playwright/test";

import {
  expectNoSidewaysScroll,
  SIGNED_IN,
  toast,
  watchForProblems,
} from "./support";

const ONE_PIXEL_PNG =
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==";

test.use({ storageState: SIGNED_IN });

async function openManualEntry(page: Page) {
  await page.goto("/wallet");
  await page
    .getByRole("button", { name: "Add transaction", exact: true })
    .click();
  await page.getByRole("menuitem", { name: "Manual entry" }).click();
  const dialog = page.getByRole("dialog", { name: "Add transaction" });
  await expect(dialog.getByLabel("Amount")).toBeVisible();
  return dialog;
}

test("an expense is added with the keyboard and undone", async ({ page }) => {
  const problems = watchForProblems(page);
  const dialog = await openManualEntry(page);
  await expectNoSidewaysScroll(page);
  // Amount, category, payment method and date: no description, and receipts come with Edit.
  await expect(dialog.getByLabel(/Description/)).toHaveCount(0);
  await expect(dialog.getByLabel(/Receipt/)).toHaveCount(0);
  // Income has no payment method; Others takes a name.
  await dialog.getByRole("radio", { name: "Income" }).click();
  await expect(dialog.getByLabel("Payment method")).toHaveCount(0);
  await dialog.getByLabel("Category").selectOption({ label: "Other income" });
  await expect(dialog.getByLabel(/Category name/)).toBeVisible();
  await dialog.getByRole("radio", { name: "Expense" }).click();
  await expect(dialog.getByLabel("Payment method")).toBeVisible();

  // Every problem at once, and the first one focused.
  await dialog.getByRole("button", { name: "Save transaction" }).press("Enter");
  await expect(dialog.getByText("Enter an amount.")).toBeVisible();
  await expect(dialog.getByText("Choose a category.")).toBeVisible();
  await expect(dialog.getByLabel("Amount")).toBeFocused();

  await page.keyboard.type("450.50");
  await dialog.getByLabel("Category").selectOption({ label: "Food & Dining" });
  const created = page.waitForResponse(
    (response) =>
      response.request().method() === "POST" &&
      response.url().endsWith("/api/v1/transactions"),
  );
  await dialog.getByLabel("Date").press("Enter");
  const { id, date } = (await (await created).json()) as {
    id: string;
    date: string;
  };

  const saved =
    /^Transaction saved · −₹450\.50 · Food & Dining · \d\d \w{3} \d{4}$/;
  await expect(page.getByText(saved)).toBeVisible();
  // Done: the dialog closes on Wallet View.
  await expect(dialog).toBeHidden();
  await expect(page).toHaveURL(/\/wallet/);

  // Whether it is listed, by its id: other tests add food on the same day.
  const isListed = () =>
    page.evaluate(
      async ([transactionId, day]) => {
        const query = `category_id=food&date_from=${day}&date_to=${day}&page_size=100`;
        const { items } = (await (
          await fetch(`/api/v1/transactions?${query}`)
        ).json()) as {
          items: { id: string }[];
        };
        return items.some((item) => item.id === transactionId);
      },
      [id, date] as const,
    );
  expect(await isListed()).toBe(true);

  await page.getByRole("button", { name: "Undo" }).click();
  await expect(toast(page, "Transaction removed")).toBeVisible();
  await expect.poll(isListed).toBe(false);
  expect(problems).toEqual([]);
});

test("a transaction is found, edited, given a receipt, deleted, brought back and exported", async ({
  page,
}) => {
  const problems = watchForProblems(page);
  // A rupee amount no other test uses, so the row is this test's own.
  const rupees = 90_000 + Math.floor(Math.random() * 9_000);
  const shown = (value: number) => `₹${value.toLocaleString("en-IN")}.50`;
  await page.goto("/wallet");
  // Added through the API: this test is about the list. The second one stays, so deleting
  // the first never leaves the month empty, which would swap the list for the empty state.
  const statuses = await page.evaluate(async (amount) => {
    const add = (body: object) =>
      fetch("/api/v1/transactions", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify(body),
      }).then((response) => response.status);
    return [
      await add({
        amount: `${amount}.50`,
        category_id: "groc",
        date: "2026-12-01",
      }),
      await add({ amount: "60", category_id: "food", date: "2026-12-01" }),
    ];
  }, rupees);
  expect(statuses).toEqual([201, 201]);

  await page.reload();
  await page.getByRole("button", { name: "Show transactions" }).click();
  await expect(page.getByRole("table")).toBeVisible();
  await expect(page.getByLabel("Search")).toHaveCount(0);
  await expect(
    page.getByRole("columnheader", { name: "Description" }),
  ).toHaveCount(0);
  // Phones keep the filters behind a button.
  const filtersButton = page.getByRole("button", { name: /^Filters/ });
  if (await filtersButton.isVisible()) await filtersButton.click();
  await page
    .getByLabel("Category", { exact: true })
    .selectOption({ label: "Groceries" });
  await page.getByLabel("Sort by").selectOption("largest");
  const rowNamed = (amount: string) =>
    page.getByRole("row").filter({
      has: page.getByRole("button", {
        name: `Edit Groceries, ${amount}, 01 Dec 2026`,
      }),
    });
  let row = rowNamed(shown(rupees));
  await expect(row).toHaveCount(1);
  await expect(row.getByText(`−${shown(rupees)}`)).toBeVisible();
  await expectNoSidewaysScroll(page);

  await row.getByRole("button", { name: /^Edit / }).click();
  const dialog = page.getByRole("dialog", { name: "Edit transaction" });
  await expect(dialog.getByLabel("Amount")).toHaveValue(`${rupees}.50`);
  await expect(dialog.getByLabel(/Description/)).toHaveCount(0);
  await dialog.getByLabel("Amount").fill(`${rupees + 1}.50`);
  await dialog.getByRole("button", { name: "Save changes" }).click();
  await expect(toast(page, "Transaction updated")).toBeVisible();
  row = rowNamed(shown(rupees + 1));
  await expect(row.getByText(`−${shown(rupees + 1)}`)).toBeVisible();

  // A receipt is added by editing.
  await row.getByRole("button", { name: /^Edit / }).click();
  await dialog.getByLabel("Receipt or bill").setInputFiles({
    name: "bill.png",
    mimeType: "image/png",
    buffer: Buffer.from(ONE_PIXEL_PNG, "base64"),
  });
  await expect(toast(page, "Receipt added")).toBeVisible();
  await dialog.getByRole("button", { name: "Close" }).click();
  await expect(
    row.getByRole("link", { name: /^Receipt for Groceries/ }),
  ).toBeVisible();

  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "Export CSV" }).click();
  const csv = await download;
  expect(csv.suggestedFilename()).toMatch(
    /^spendnice-transactions-\d{4}-\d{2}-\d{2}\.csv$/,
  );
  const text = await readFile(await csv.path(), "utf8");
  // Quoted or not, the row as the API wrote it, with no description.
  const cells = [
    "01 Dec 2026",
    "Groceries",
    "Expense",
    "UPI",
    `-${rupees + 1}.50`,
    "Manual",
  ];
  expect(text).toMatch(
    new RegExp(cells.map((cell) => `"?${cell}"?`).join(",")),
  );

  await row.getByRole("button", { name: /^Delete / }).click();
  await page
    .getByRole("alertdialog")
    .getByRole("button", { name: "Delete" })
    .click();
  await expect(toast(page, "Transaction deleted")).toBeVisible();
  await expect(row).toHaveCount(0);
  await page.getByRole("button", { name: "Undo" }).click();
  await expect(toast(page, "Transaction restored")).toBeVisible();
  await expect(row).toHaveCount(1);
  expect(problems).toEqual([]);

  // Leave the account as it was found. By keyboard: on desktop the toast can cover the row.
  await row.getByRole("button", { name: /^Delete / }).press("Enter");
  await page
    .getByRole("alertdialog")
    .getByRole("button", { name: "Delete" })
    .click();
  await expect(row).toHaveCount(0);
});
