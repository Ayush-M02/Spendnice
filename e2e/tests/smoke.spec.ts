import { expect, test } from '@playwright/test';

import { backgroundOf, DARK } from './support';

test('follows the system theme by default', async ({ page }) => {
  await page.emulateMedia({ colorScheme: 'dark' });
  await page.goto('/sign-in');
  expect(await backgroundOf(page)).toBe(DARK);
});

test('sends security headers and a new CSP nonce each time', async ({ request }) => {
  const [first, second] = [await request.get('/sign-in'), await request.get('/sign-in')];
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
