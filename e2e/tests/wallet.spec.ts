import type { Page } from "@playwright/test";
import { expect, test } from "@playwright/test";

import { expectNoSidewaysScroll, SIGNED_IN, watchForProblems } from "./support";

test.use({ storageState: SIGNED_IN });

interface Summary {
  today: string;
  period: { date_from: string };
  kpis: {
    available_balance_paise: number;
    starting_amount_paise: number;
    total_expenses_paise: number;
  };
}

/** What the API says for the period in the page's address. The account is shared, so the
 * figures are compared with the API's rather than fixed. */
function summaryFor(page: Page): Promise<Summary> {
  return page.evaluate(async () => {
    const response = await fetch(
      `/api/v1/wallet/summary${window.location.search}`,
    );
    return (await response.json()) as Summary;
  });
}

/** `₹1,50,000` or `−₹450.50`, as the page writes paise. */
function rupees(paise: number): string {
  const whole = Math.abs(paise) % 100 === 0;
  const text = new Intl.NumberFormat("en-IN", {
    minimumFractionDigits: whole ? 0 : 2,
    maximumFractionDigits: whole ? 0 : 2,
  }).format(Math.abs(paise) / 100);
  return `${paise < 0 ? "−" : ""}₹${text}`;
}

/** The band shows the API's figures. Retried, because other tests write to the same account
 * meanwhile and live sync then brings the page up to date. */
async function expectFiguresOf(page: Page) {
  const band = page.getByRole("region", { name: "Balance" });
  await expect(async () => {
    const { kpis } = await summaryFor(page);
    const shown = { timeout: 1_000 };
    await expect(
      band.getByText(rupees(kpis.available_balance_paise)).first(),
    ).toBeVisible(shown);
    await expect(
      band.getByText(rupees(kpis.starting_amount_paise)).first(),
    ).toBeVisible(shown);
    await expect(
      band.getByText(rupees(kpis.total_expenses_paise)).first(),
    ).toBeVisible(shown);
  }).toPass({ timeout: 15_000 });
}

test("the period filter moves between months, weeks and a custom range", async ({
  page,
}) => {
  const problems = watchForProblems(page);
  await page.goto("/wallet");
  // At least one transaction, so the page has figures rather than its empty state.
  const { today } = await summaryFor(page);
  const added = await page.evaluate(async (date) => {
    const response = await fetch("/api/v1/transactions", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        amount: "320",
        category_id: "trans",
        date,
      }),
    });
    return response.status;
  }, today);
  expect(added).toBe(201);
  await page.reload();

  await expect(page.getByText(/^Showing/)).toContainText("month to date");
  await expectFiguresOf(page);
  await expect(page.getByRole("button", { name: "Next month" })).toBeDisabled();
  await expectNoSidewaysScroll(page);

  // The formula, on tap as much as on click.
  await page.getByRole("button", { name: "About Available balance" }).click();
  await expect(page.getByRole("dialog")).toContainText("Starting amount ₹");
  await page.keyboard.press("Escape");

  await page.getByRole("link", { name: "Previous month" }).click();
  await expect(page).toHaveURL(/\?mode=month&m=\d{4}-\d{2}$/);
  await expect(page.getByRole("link", { name: "Next month" })).toBeVisible();
  await expectFiguresOf(page);
  // The period survives a reload.
  const lastMonth = page.url();
  await page.reload();
  await expect(page).toHaveURL(lastMonth);
  await expect(page.getByText(/^Showing/)).not.toContainText("to date");

  await page.getByRole("radio", { name: "Weekly" }).click();
  await expect(page).toHaveURL(/\?mode=week$/);
  await expect(page.getByText(/^Showing Week of/)).toBeVisible();
  await expectFiguresOf(page);

  await page.getByRole("radio", { name: "Custom" }).click();
  await page.getByLabel("From", { exact: true }).fill(today);
  await page.getByLabel("To", { exact: true }).fill(today);
  await page.getByRole("button", { name: "Apply" }).click();
  await expect(page).toHaveURL(`/wallet?mode=custom&from=${today}&to=${today}`);
  await expect(page.getByText(/^Showing Custom range/)).toBeVisible();
  await expectFiguresOf(page);
  expect(problems).toEqual([]);
});

test("an address the API refuses opens the current month", async ({ page }) => {
  await page.goto("/wallet?m=2026-13");
  await expect(page).toHaveURL(/\/wallet$/);
  await expect(
    page.getByRole("heading", { name: /^Welcome back/ }),
  ).toBeVisible();
});

test("a category shows on its slice and opens with the keyboard", async ({
  page,
}) => {
  const problems = watchForProblems(page);
  await page.goto("/wallet");
  const { today } = await summaryFor(page);
  // An expense in this month, so the category is in the chart.
  const added = await page.evaluate(async (date) => {
    const response = await fetch("/api/v1/transactions", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({
        amount: "180",
        category_id: "trans",
        date,
      }),
    });
    return response.status;
  }, today);
  expect(added).toBe(201);
  await page.reload();

  const chart = page.getByRole("group", { name: /^Spending by category/ });
  const row = chart.getByRole("button", { name: /^Transportation,/ });
  // Its name appears in the hole only while it is pointed at or focused.
  const hole = chart.locator("text", { hasText: "Transportation" });
  await expect(hole).toHaveCount(0);
  await row.focus();
  await expect(hole).toHaveCount(1);
  await page.keyboard.press("Enter");
  await expect(row).toHaveAttribute("aria-pressed", "true");
  const panel = page.getByRole("region", { name: "Transportation details" });
  // Retried: other tests write to the same account meanwhile.
  await expect(async () => {
    const detail = await page.evaluate(
      async (month) => {
        const response = await fetch(
          `/api/v1/wallet/categories/trans?mode=month&m=${month}`,
        );
        return (await response.json()) as {
          amount_paise: number;
          transaction_count: number;
        };
      },
      today.slice(0, 7),
    );
    const count = detail.transaction_count;
    await expect(panel).toContainText(
      `${rupees(detail.amount_paise)} across ${count} transaction${count === 1 ? "" : "s"}`,
      { timeout: 1_000 },
    );
  }).toPass({ timeout: 15_000 });
  await expect(panel.getByText("−₹180").first()).toBeVisible();
  await expectNoSidewaysScroll(page);

  await panel.getByRole("button", { name: "Close category details" }).click();
  await expect(panel).toBeHidden();
  await expect(row).toBeFocused();

  // The full list, filtered to the category.
  await row.press("Enter");
  await panel
    .getByRole("button", { name: /^See (all \d+|it) in history$/ })
    .click();
  await expect(
    page.getByRole("button", { name: "Hide transactions" }),
  ).toBeVisible();
  const table = page.getByRole("table");
  await expect(table.getByText("−₹180").first()).toBeVisible();
  await expect(table.getByText("Transportation").first()).toBeVisible();
  await expect(table.getByText("Food & Dining")).toHaveCount(0);
  expect(problems).toEqual([]);
});
