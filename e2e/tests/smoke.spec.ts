import type { Page } from '@playwright/test';
import { expect, test } from '@playwright/test';

/** Collect anything the browser blocked or that crashed while a test runs. */
function watchForProblems(page: Page): string[] {
  const problems: string[] = [];
  page.on('pageerror', (error) => problems.push(error.message));
  page.on('console', (message) => {
    if (/content security policy|hydrat/i.test(message.text())) problems.push(message.text());
  });
  return problems;
}

const background = (page: Page) =>
  page.evaluate(() => getComputedStyle(document.body).backgroundColor);

const LIGHT = 'rgb(226, 239, 233)';
const DARK = 'rgb(12, 21, 19)';

test('shows limits from the API and keeps the chosen theme', async ({ page }) => {
  const problems = watchForProblems(page);
  await page.goto('/');
  await expect(page.getByText('10 MB')).toBeVisible();
  await expect(page.getByText('01 Sep 2026')).toBeVisible();
  expect(await background(page)).toBe(LIGHT);

  await page.getByRole('radio', { name: 'Dark' }).click();
  await expect.poll(() => background(page)).toBe(DARK);

  // Rendered by the server, so there is no flash: check the HTML before any script runs.
  const html = await (await page.request.get('/')).text();
  expect(html).toMatch(/<html[^>]*data-theme="dark"/);
  await page.reload();
  expect(await background(page)).toBe(DARK);
  await expect(page.getByRole('radio', { name: 'Dark' })).toBeChecked();
  expect(problems).toEqual([]);
});

test('follows the system theme by default', async ({ page }) => {
  await page.emulateMedia({ colorScheme: 'dark' });
  await page.goto('/');
  expect(await background(page)).toBe(DARK);
});

test('can change theme with the keyboard alone', async ({ page }) => {
  await page.goto('/');
  // Radix makes the group focusable once React has loaded.
  await expect(page.getByRole('radiogroup', { name: 'Theme' })).toHaveAttribute('tabindex', '0');
  await page.keyboard.press('Tab');
  await expect(page.getByRole('radio', { name: 'System' })).toBeFocused();
  // Held briefly, as a finger does: Radix moves focus in a timer and selects only if the key
  // is still down by then.
  await page.keyboard.press('ArrowLeft', { delay: 50 });
  await expect(page.getByRole('radio', { name: 'Dark' })).toBeChecked();
});

test('never scrolls sideways', async ({ page }) => {
  await page.goto('/');
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(overflow).toBe(0);
});

test('sends security headers and a new CSP nonce each time', async ({ request }) => {
  const [first, second] = [await request.get('/'), await request.get('/')];
  const nonce = /'nonce-([^']+)'/;
  const policy = first.headers()['content-security-policy'] ?? '';
  expect(policy).toContain("frame-ancestors 'none'");
  expect(policy.match(nonce)?.[1]).toBeTruthy();
  expect(policy).not.toBe(second.headers()['content-security-policy']);
  expect(first.headers()).toMatchObject({
    'x-content-type-options': 'nosniff',
    'referrer-policy': 'strict-origin-when-cross-origin',
    'cross-origin-opener-policy': 'same-origin',
  });
  expect(first.headers()['x-powered-by']).toBeUndefined();
});
