import { expect, test } from '@playwright/test';

import { expectNoSidewaysScroll, SIGNED_IN, toast, watchForProblems } from './support';

test.use({ storageState: SIGNED_IN });

test('set the overall budget, then look back at an earlier month', async ({ page }) => {
  const problems = watchForProblems(page);
  await page.goto('/budget');
  const form = page.getByRole('form', { name: 'Set overall budget' });
  // Both projects share the account, so both save the same budget.
  await form.getByLabel('Amount').fill('40,000');
  await form.getByLabel('Period').selectOption('monthly');
  const saved = page.waitForResponse(
    (response) =>
      response.request().method() === 'PUT' && response.url().endsWith('/budgets/overall'),
  );
  await form.getByRole('button', { name: 'Save budget' }).click();
  expect((await saved).status()).toBe(200);
  await expect(toast(page, 'Overall budget saved')).toBeVisible();
  const glance = page.getByRole('region', { name: /at a glance$/ });
  // Budget comes first; Left shows the same amount while nothing has been spent.
  await expect(glance.getByText('₹40,000', { exact: true }).first()).toBeVisible();
  await expect(glance.getByRole('heading', { name: /^(Left|Over)$/ })).toBeVisible();
  await expectNoSidewaysScroll(page);

  await page.reload();
  await expect(form.getByLabel('Amount')).toHaveValue('40000');
  await expect(page.getByRole('button', { name: 'Next month' })).toBeDisabled();

  // Before Oct 2026 there is no earlier month to step to.
  const previous = page.getByRole('link', { name: 'Previous month' });
  if ((await previous.count()) > 0) {
    await previous.click();
    await expect(page).toHaveURL(/\/budget\?month=\d{4}-\d{2}$/);
    await expect(page.getByRole('heading', { name: /is view-only$/ })).toBeVisible();
    await expect(page.getByLabel('Amount')).toHaveCount(0);
    await page.getByRole('link', { name: 'Go to this month' }).click();
    await expect(page).toHaveURL(/\/budget$/);
    await expect(form.getByLabel('Amount')).toHaveValue('40000');
  }
  expect(problems).toEqual([]);
});

test('a month that cannot be shown leads to this month', async ({ page }) => {
  await page.goto('/budget?month=2020-01');
  await expect(page).toHaveURL(/\/budget$/);
  await expect(page.getByRole('form', { name: 'Set overall budget' })).toBeVisible();
});
