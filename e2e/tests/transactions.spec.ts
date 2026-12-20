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
