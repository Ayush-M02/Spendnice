import type { Page } from '@playwright/test';
import { expect, test } from '@playwright/test';

import { emailedLink, expectNoSidewaysScroll, toast, watchForProblems } from './support';

const PAGES = [
  ['/sign-in', 'Welcome back'],
  ['/sign-up', 'Create your account'],
  ['/forgot-password', 'Forgot your password?'],
  ['/reset-password#token=made-up', 'Set a new password'],
  ['/reset-password', 'This link has expired'],
  ['/verify-email', 'This link is incomplete'],
  ['/terms', 'Terms'],
  ['/privacy', 'Privacy Policy'],
] as const;

const heading = (page: Page, name: string) => page.getByRole('heading', { level: 1, name });
const button = (page: Page, name: string) => page.getByRole('button', { name });

for (const [path, title] of PAGES) {
  test(`${path} opens cleanly and fits`, async ({ page }) => {
    const problems = watchForProblems(page);
    await page.goto(path);
    await expect(heading(page, title)).toBeVisible();
    await expectNoSidewaysScroll(page);
    expect(problems).toEqual([]);
  });
}

test('an account can be created, verified, used, given a new password and a new email', async ({
  page,
  browser,
}, testInfo) => {
  // Once per run: the API limits how many accounts and emails one address can ask for.
  test.skip(testInfo.project.name !== 'desktop');
  // A whole account's life, with four emails to wait for.
  test.slow();
  const problems = watchForProblems(page);
  const id = crypto.randomUUID();
  const email = `e2e-${id}@example.com`;
  const [password, newPassword, lastPassword] = [`first ${id}`, `second ${id}`, `third ${id}`];

  await test.step('sign up', async () => {
    await page.goto('/sign-up');
    await page.getByLabel('Full name').fill('Ananya Iyer');
    await page.getByLabel('Email').fill(email);
    await page.getByLabel('Password', { exact: true }).fill(password);
    await button(page, 'Create account').click();
    await expect(heading(page, 'Check your email')).toBeFocused();
    await expect(page.getByText(email)).toBeVisible();
  });

  await test.step('verify, with a link that works once', async () => {
    const link = await emailedLink(page, email, 'Verify your email for Spendnice');
    await page.goto(link);
    await expect(heading(page, 'You’re all set')).toBeVisible();
    await expect(page).toHaveURL('/verify-email');

    await page.goto('/');
    await page.goto(link);
    await button(page, 'Send a new link').click();
    await expect(heading(page, 'You’re already verified')).toBeVisible();
  });

  await test.step('sign in', async () => {
    await page.getByRole('link', { name: 'Sign in' }).click();
    await page.getByLabel('Email').fill(email);
    await page.getByLabel('Password', { exact: true }).fill('not the password');
    await button(page, 'Sign in').click();
    await expect(page.getByRole('alert').first()).toHaveText('Email or password is incorrect.');

    await page.getByLabel('Password', { exact: true }).fill(password);
    await page.keyboard.press('Enter');
    await expect(page).toHaveURL('/wallet');
    expect((await page.request.get('/api/v1/auth/me')).status()).toBe(200);
  });

  await test.step('reset the password, which signs out everywhere', async () => {
    await page.goto('/forgot-password');
    await page.getByLabel('Email').fill(email);
    await button(page, 'Send reset link').click();
    await expect(heading(page, 'Check your email')).toBeVisible();

    await page.goto(await emailedLink(page, email, 'Reset your Spendnice password'));
    await page.getByLabel('New password', { exact: true }).fill(newPassword);
    await page.getByLabel('Confirm new password').fill(newPassword);
    await button(page, 'Save new password').click();
    await expect(heading(page, 'Password updated')).toBeVisible();
    await expect(page).toHaveURL('/reset-password');
    expect((await page.request.get('/api/v1/auth/me')).status()).toBe(401);
  });

  await test.step('sign in with the new password', async () => {
    await page.getByRole('link', { name: 'Sign in' }).click();
    await page.getByLabel('Email').fill(email);
    await page.getByLabel('Password', { exact: true }).fill(newPassword);
    await button(page, 'Sign in').click();
    await expect(page).toHaveURL('/wallet');
    await expect(page.getByText('Verify your email')).toBeHidden();
  });

  await test.step('change the password, which signs out other devices only', async () => {
    const other = await browser.newContext({
      storageState: await page.context().storageState(),
    });
    await page.goto('/settings');
    await button(page, 'Change password').click();
    await page.getByLabel('Current password').fill('not the password');
    await page.getByLabel('New password', { exact: true }).fill(lastPassword);
    await page.getByLabel('Confirm new password').fill(lastPassword);
    await button(page, 'Update password').click();
    await expect(page.getByLabel('Current password')).toHaveAttribute('aria-invalid', 'true');

    await page.getByLabel('Current password').fill(newPassword);
    await button(page, 'Update password').click();
    await expect(toast(page, 'Password updated. Your other devices are signed out.')).toBeVisible();
    expect((await page.request.get('/api/v1/auth/me')).status()).toBe(200);
    expect((await other.request.get('/api/v1/auth/me')).status()).toBe(401);
    await other.close();
  });

  await test.step('change the email, with a link sent to the new address', async () => {
    const newEmail = `e2e-${id}-new@example.com`;
    await page.goto('/profile');
    await button(page, 'Edit profile').click();
    await page.getByLabel('Email address').fill(newEmail);
    await page.getByLabel('Current password').fill(lastPassword);
    await button(page, 'Save changes').click();
    await expect(toast(page, 'Check your inbox to confirm your new email.')).toBeVisible();
    await expect(page.getByText(`Waiting for you to confirm ${newEmail}`)).toBeVisible();

    await page.goto(await emailedLink(page, newEmail, 'Confirm your new email for Spendnice'));
    await expect(heading(page, 'Your email has changed')).toBeVisible();
    await page.getByRole('link', { name: 'Go to Profile' }).click();
    await expect(page.getByText(newEmail)).toBeVisible();
    await expect(page.getByText('Verified')).toBeVisible();
  });

  await test.step('log out', async () => {
    await page.goto('/settings');
    await button(page, 'Log out').click();
    await page.getByRole('alertdialog').getByRole('button', { name: 'Log out' }).click();
    await expect(page).toHaveURL('/sign-in');
    await page.goBack();
    // The path only: Next.js can leave its own `_rsc` parameter behind here.
    await expect(page).toHaveURL((url) => url.pathname === '/sign-in');
  });
  expect(problems).toEqual([]);
});

test('the theme button switches and is remembered', async ({ page }) => {
  await page.goto('/sign-in');
  await button(page, 'Switch to dark theme').click();
  await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
  await page.reload();
  await expect(button(page, 'Switch to light theme')).toBeVisible();
});
