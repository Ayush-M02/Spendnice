import type { Page } from '@playwright/test';
import { expect, test } from '@playwright/test';

import { expectNoSidewaysScroll, SIGNED_IN, watchForProblems } from './support';

test.use({ storageState: SIGNED_IN });

const MARKER = 'Alert check';

/** Through the API, as the signed-in page: clears what an earlier try left, then sets the budget. */
function prepare(page: Page, categoryId: string) {
  return page.evaluate(
    async ({ id, marker }) => {
      const json = { 'content-type': 'application/json' };
      await fetch('/api/v1/preferences', {
        method: 'PATCH',
        headers: json,
        body: JSON.stringify({ alerts_enabled: true }),
      });
      const found = await fetch(`/api/v1/transactions?q=${encodeURIComponent(marker)}`);
      const { items } = (await found.json()) as { items: { id: string; category_id: string }[] };
      for (const item of items.filter(({ category_id }) => category_id === id)) {
        await fetch(`/api/v1/transactions/${item.id}`, { method: 'DELETE' });
      }
      await fetch(`/api/v1/budgets/categories/${id}`, {
        method: 'PUT',
        headers: json,
        body: JSON.stringify({ amount: '1,000' }),
      });
      const overview = (await (await fetch('/api/v1/budgets')).json()) as {
        categories: { category_id: string; usage: { budget_paise: number; spent_paise: number } }[];
      };
      return overview.categories.find(({ category_id }) => category_id === id)!.usage;
    },
    { id: categoryId, marker: MARKER },
  );
}

function cleanUp(page: Page, categoryId: string) {
  return page.evaluate(
    async ({ id, marker }) => {
      const found = await fetch(`/api/v1/transactions?q=${encodeURIComponent(marker)}`);
      const { items } = (await found.json()) as { items: { id: string; category_id: string }[] };
      for (const item of items.filter(({ category_id }) => category_id === id)) {
        await fetch(`/api/v1/transactions/${item.id}`, { method: 'DELETE' });
      }
      await fetch(`/api/v1/budgets/categories/${id}`, { method: 'DELETE' });
    },
    { id: categoryId, marker: MARKER },
  );
}

test('an expense that crosses a budget raises a toast, the bell and an alert', async ({
  page,
}, testInfo) => {
  const problems = watchForProblems(page);
  // The projects share the account and run side by side, so each has a category no other
  // spec uses.
  const [id, name] =
    testInfo.project.name === 'phone' ? ['edu', 'Education'] : ['health', 'Healthcare'];
  await page.goto('/wallet');
  const usage = await prepare(page, id);
  // Just enough to go over, whatever this month has spent in it already.
  const rupees = Math.floor((usage.budget_paise - usage.spent_paise) / 100) + 50;

  try {
    await page.reload();
    await page.getByRole('button', { name: 'Add transaction', exact: true }).click();
    await page.getByRole('menuitem', { name: 'Manual entry' }).click();
    const dialog = page.getByRole('dialog', { name: 'Add transaction' });
    await dialog.getByLabel('Amount').fill(String(rupees));
    await dialog.getByLabel('Category').selectOption({ label: name });
    await dialog
      .getByLabel('Description or merchant')
      .fill(`${MARKER} ${crypto.randomUUID().slice(0, 8)}`);
    await dialog.getByRole('button', { name: 'Save transaction' }).click();

    // The overall budget may cross at the same time, which makes one toast for both.
    await expect(
      page.getByText(new RegExp(`^(${name} just crossed its budget|\\d budgets need attention)$`)),
    ).toBeVisible();
    // The form stays open for the next entry; See budget closes it on the way.
    await page.getByRole('button', { name: 'See budget' }).click();
    await expect(dialog).toBeHidden();
    await expect(page).toHaveURL(/\/budget$/);

    await page.goto('/wallet');
    const bell = page.getByRole('button', { name: 'Budget alerts' });
    await expect(bell).toHaveAccessibleDescription(/^\d+ budgets? needs? attention$/);
    await bell.click();
    const list = page.getByRole('dialog', { name: 'Budget alerts' });
    await expect(list.getByText(name, { exact: true })).toBeVisible();
    await list.getByRole('link', { name: 'See all on Budget' }).click();

    await expect(page).toHaveURL(/\/budget#alerts$/);
    await expect(
      page.getByRole('heading', { name: 'Budget alerts', exact: true }),
    ).toBeInViewport();
    await expect(page.getByText(/crossed the limit in \w+ \d{4}\.$/)).toBeVisible();
    const card = page.getByRole('listitem').filter({ has: page.getByRole('heading', { name }) });
    await expect(card.getByText(/^(Budget crossed|Repeatedly over)$/)).toBeVisible();
    await expectNoSidewaysScroll(page);

    await page.getByRole('tab', { name: 'Budget vs actual' }).click();
    await expect(page).toHaveURL(/\/budget\?view=actual/);
    await expect(page.getByRole('heading', { name: 'Budget vs actual by month' })).toBeVisible();
    await page.getByRole('tab', { name: 'Category-wise' }).click();
    await expect(page).toHaveURL(/\/budget\?tab=category&view=actual/);
    await expect(
      page.getByText(new RegExp(`^₹[\\d,]+ · \\d+% · ₹[\\d,]+ over$`)).first(),
    ).toBeVisible();
    await expectNoSidewaysScroll(page);
  } finally {
    await cleanUp(page, id);
  }
  expect(problems).toEqual([]);
});
