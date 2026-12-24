import { readFile } from 'node:fs/promises';

import type { Page } from '@playwright/test';
import { expect, test } from '@playwright/test';

import { expectNoSidewaysScroll, SIGNED_IN, toast, watchForProblems } from './support';

const ONE_PIXEL_PNG =
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==';

test.use({ storageState: SIGNED_IN });

async function openManualEntry(page: Page) {
  await page.goto('/wallet');
  await page.getByRole('button', { name: 'Add transaction', exact: true }).click();
  await page.getByRole('menuitem', { name: 'Manual entry' }).click();
  const dialog = page.getByRole('dialog', { name: 'Add transaction' });
  await expect(dialog.getByLabel('Amount')).toBeVisible();
  return dialog;
}

test('an expense is added with the keyboard, with its receipt, and undone', async ({ page }) => {
  const problems = watchForProblems(page);
  const dialog = await openManualEntry(page);
  await expectNoSidewaysScroll(page);

  // Every problem at once, and the first one focused.
  await dialog.getByRole('button', { name: 'Save transaction' }).press('Enter');
  await expect(dialog.getByText('Enter an amount.')).toBeVisible();
  await expect(dialog.getByText('Choose a category.')).toBeVisible();
  await expect(dialog.getByLabel('Amount')).toBeFocused();

  // A description made unique by the test, so the list holds only this one.
  const description = `Lunch ${crypto.randomUUID().slice(0, 8)}`;
  await page.keyboard.type('450.50');
  await dialog.getByLabel('Category').selectOption({ label: 'Food & Dining' });
  await dialog.getByLabel('Description or merchant').fill(description);
  await dialog.getByLabel('Receipt or bill (optional)').setInputFiles({
    name: 'bill.png',
    mimeType: 'image/png',
    buffer: Buffer.from(ONE_PIXEL_PNG, 'base64'),
  });
  await dialog.getByLabel('Description or merchant').press('Enter');

  const saved = /^Transaction saved · −₹450\.50 · Food & Dining · \d\d \w{3} \d{4}$/;
  await expect(page.getByText(saved)).toBeVisible();
  await expect(dialog.getByLabel('Amount')).toBeFocused();
  await expect(dialog.getByLabel('Amount')).toHaveValue('');

  const find = () =>
    page.evaluate(async (text) => {
      const response = await fetch(`/api/v1/transactions?q=${encodeURIComponent(text)}`);
      const { items } = (await response.json()) as {
        items: { amount_paise: number; attachment: { mime_type: string } | null }[];
      };
      return items.map((item) => [item.amount_paise, item.attachment?.mime_type ?? null]);
    }, description);
  // The receipt goes up after the save.
  await expect.poll(find).toEqual([[45050, 'image/png']]);

  await page.getByRole('button', { name: 'Undo' }).click();
  await expect(toast(page, 'Transaction removed')).toBeVisible();
  await expect.poll(find).toEqual([]);
  expect(problems).toEqual([]);
});

test('a transaction is found, edited, deleted, brought back and exported', async ({ page }) => {
  const problems = watchForProblems(page);
  const description = `Groceries ${crypto.randomUUID().slice(0, 8)}`;
  await page.goto('/wallet');
  // Added through the API: this test is about the list. The second one stays, so deleting
  // the first never leaves the month empty, which would swap the list for the empty state.
  const statuses = await page.evaluate(async (text) => {
    const add = (body: object) =>
      fetch('/api/v1/transactions', {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify(body),
      }).then((response) => response.status);
    return [
      await add({ amount: '1240.50', category_id: 'groc', description: text, date: '2026-12-01' }),
      await add({ amount: '60', category_id: 'food', description: 'Chai', date: '2026-12-01' }),
    ];
  }, description);
  expect(statuses).toEqual([201, 201]);

  await page.reload();
  await page.getByRole('button', { name: 'Show transactions' }).click();
  await page.getByLabel('Search').fill(description);
  const row = page.getByRole('row').filter({ hasText: description });
  await expect(row).toHaveCount(1);
  await expect(row.getByText('−₹1,240.50')).toBeVisible();
  await expectNoSidewaysScroll(page);

  await row.getByRole('button', { name: `Edit ${description}` }).click();
  const dialog = page.getByRole('dialog', { name: 'Edit transaction' });
  await expect(dialog.getByLabel('Amount')).toHaveValue('1240.50');
  await dialog.getByLabel('Amount').fill('1300');
  await dialog.getByRole('button', { name: 'Save changes' }).click();
  await expect(toast(page, 'Transaction updated')).toBeVisible();
  await expect(row.getByText('−₹1,300')).toBeVisible();

  const download = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Export CSV' }).click();
  const csv = await download;
  expect(csv.suggestedFilename()).toMatch(/^spendnice-transactions-\d{4}-\d{2}-\d{2}\.csv$/);
  const text = await readFile(await csv.path(), 'utf8');
  // Quoted or not, the row as the API wrote it.
  const cells = ['01 Dec 2026', description, 'Groceries', 'Expense', 'UPI', '-1300.00', 'Manual'];
  expect(text).toMatch(new RegExp(cells.map((cell) => `"?${cell}"?`).join(',')));

  await row.getByRole('button', { name: `Delete ${description}` }).click();
  await page.getByRole('alertdialog').getByRole('button', { name: 'Delete' }).click();
  await expect(toast(page, 'Transaction deleted')).toBeVisible();
  await expect(row).toHaveCount(0);
  await page.getByRole('button', { name: 'Undo' }).click();
  await expect(toast(page, 'Transaction restored')).toBeVisible();
  await expect(row).toHaveCount(1);
  expect(problems).toEqual([]);

  // Leave the account as it was found.
  await row.getByRole('button', { name: `Delete ${description}` }).click();
  await page.getByRole('alertdialog').getByRole('button', { name: 'Delete' }).click();
  await expect(row).toHaveCount(0);
});
