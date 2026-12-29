import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';

import type { Me, PreferencesDetails } from '@/api';
import { Providers } from '@/components/layout/Providers';

import { AccountMenu, Settings } from '.';

const router = vi.hoisted(() => ({ refresh: vi.fn(), replace: vi.fn() }));
vi.mock('next/navigation', () => ({ useRouter: () => router }));

const user: Me = {
  id: 'u',
  full_name: 'Ananya Iyer',
  email: 'a@example.com',
  is_email_verified: true,
  password_changed_on: '2026-12-11',
  theme: 'system',
  pending_email: null,
  photo_url: null,
};
const preferences: PreferencesDetails = {
  theme: 'system',
  alerts_enabled: true,
  humour_enabled: true,
  warn_threshold_pct: 80,
  large_expense_alert: true,
  large_expense_paise: 500000,
  email_monthly: true,
  email_weekly: false,
  email_product: false,
};

const fetchMock = vi.fn<typeof fetch>();
beforeEach(() => {
  fetchMock.mockReset();
  fetchMock.mockImplementation(async () => Response.json(preferences));
  vi.stubGlobal('fetch', fetchMock);
  router.refresh.mockReset();
  router.replace.mockReset();
});
afterEach(() => {
  delete document.documentElement.dataset.theme;
});

const page = (changes: Partial<PreferencesDetails> = {}) => (
  <Providers>
    <Settings user={user} preferences={{ ...preferences, ...changes }} />
  </Providers>
);
const toggle = (name: string) => screen.getByRole('switch', { name });
const press = (name: string) => userEvent.click(screen.getByRole('button', { name }));
const type = (label: string, text: string) => userEvent.type(screen.getByLabelText(label), text);
const sent = () =>
  fetchMock.mock.calls.map(([url, init]) => [
    init?.method,
    url,
    init?.body && (JSON.parse(String(init.body)) as unknown),
  ]);
const failure = (status: number, code: string, message: string, field_errors = {}) =>
  Response.json({ error: { code, message, field_errors, request_id: 'r' } }, { status });

it('shows what is saved, with the limit the API sets', () => {
  render(page());
  expect(toggle('Monthly money report')).toBeChecked();
  expect(toggle('Weekly spending digest')).not.toBeChecked();
  expect(toggle('Large expense alert')).toHaveAccessibleDescription(
    'Tell me about any single expense above ₹5,000',
  );
  expect(screen.getByText('Last changed 11 Dec 2026')).toBeVisible();
  expect(screen.getByRole('radio', { name: 'System default' })).toBeChecked();
});

it('saves one switch at a time, and shows later changes from the server', async () => {
  fetchMock.mockImplementation(async () => Response.json({ ...preferences, email_weekly: true }));
  const { rerender } = render(page());
  await userEvent.click(toggle('Weekly spending digest'));
  expect(toggle('Weekly spending digest')).toBeChecked();
  expect(sent()).toEqual([['PATCH', '/api/v1/preferences', { email_weekly: true }]]);
  expect(await screen.findByText('Weekly spending digest on')).toBeVisible();

  rerender(page({ email_weekly: true }));
  expect(toggle('Weekly spending digest')).toBeChecked();
  rerender(page({ email_weekly: false }));
  expect(toggle('Weekly spending digest')).not.toBeChecked();
});

it('puts a switch back when saving fails', async () => {
  fetchMock.mockResolvedValue(failure(500, 'INTERNAL', 'Something went wrong.'));
  render(page());
  await userEvent.click(toggle('Budget alerts'));
  expect(await screen.findByText('Something went wrong.')).toBeVisible();
  expect(toggle('Budget alerts')).toBeChecked();
});

it('turns off the alert choices while alerts are off', async () => {
  render(page());
  await userEvent.selectOptions(screen.getByLabelText('Warn me at'), '90% used');
  await userEvent.click(screen.getByRole('radio', { name: 'Serious' }));
  await userEvent.click(toggle('Budget alerts'));
  expect(screen.getByLabelText('Warn me at')).toBeDisabled();
  expect(screen.getByRole('radio', { name: 'Humorous' })).toBeDisabled();
  await vi.waitFor(() =>
    expect(sent().map(([, , body]) => body)).toEqual([
      { warn_threshold_pct: 90 },
      { humour_enabled: false },
      { alerts_enabled: false },
    ]),
  );
});

it('applies a theme at once and saves it', async () => {
  render(page());
  await userEvent.click(screen.getByRole('radio', { name: 'Dark' }));
  expect(document.documentElement.dataset.theme).toBe('dark');
  expect(sent()).toEqual([['PATCH', '/api/v1/preferences', { theme: 'dark' }]]);
});

it('checks a new password, explains a wrong current one, and forgets both', async () => {
  fetchMock
    .mockResolvedValueOnce(
      failure(422, 'VALIDATION_FAILED', 'Check the fields.', {
        current_password: 'That password is not right.',
      }),
    )
    .mockResolvedValueOnce(new Response(null, { status: 204 }));
  render(page());
  await press('Change password');
  await type('Current password', 'old password');
  await type('New password', 'seven quiet mangoes');
  await type('Confirm new password', 'seven quiet mango');
  await press('Update password');
  expect(screen.getByLabelText('Confirm new password')).toBeInvalid();
  expect(fetchMock).not.toHaveBeenCalled();

  await type('Confirm new password', 'es');
  await press('Update password');
  expect(await screen.findByText('That password is not right.')).toBeVisible();

  await press('Update password');
  expect(await screen.findByText(/Password updated/)).toBeVisible();
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  expect(sent()[1]).toEqual([
    'POST',
    '/api/v1/auth/change-password',
    { current_password: 'old password', new_password: 'seven quiet mangoes' },
  ]);
  await press('Change password');
  expect(screen.getByLabelText('Current password')).toHaveValue('');
});

it('asks before logging out, then leaves the app', async () => {
  fetchMock.mockResolvedValue(new Response(null, { status: 204 }));
  render(page());
  await press('Log out');
  const dialog = within(screen.getByRole('alertdialog', { name: 'Log out of Spendnice?' }));
  expect(dialog.getByRole('button', { name: 'Cancel' })).toHaveFocus();
  expect(fetchMock).not.toHaveBeenCalled();
  await userEvent.click(dialog.getByRole('button', { name: 'Log out' }));
  await vi.waitFor(() => expect(router.replace).toHaveBeenCalledWith('/sign-in'));
  expect(sent()).toEqual([['POST', '/api/v1/auth/sign-out', undefined]]);
});

it('opens Profile from Settings', () => {
  render(page());
  expect(screen.getByRole('link', { name: 'Open' })).toHaveAttribute('href', '/profile');
});

it('offers only Log out from the account in the sidebar, and asks first', async () => {
  fetchMock.mockResolvedValue(new Response(null, { status: 204 }));
  render(
    <Providers>
      <AccountMenu fullName="Ananya Iyer" photoUrl={null} />
    </Providers>,
  );
  const account = screen.getByRole('button', { name: /Account:\s*Ananya Iyer/ });
  // A menu, not a link to another page.
  expect(screen.queryByRole('link')).toBeNull();
  await userEvent.click(account);
  const items = await screen.findAllByRole('menuitem');
  expect(items.map((item) => item.textContent)).toEqual(['Log out']);
  await userEvent.click(items[0]!);
  const dialog = within(await screen.findByRole('alertdialog', { name: 'Log out of Spendnice?' }));
  await userEvent.click(dialog.getByRole('button', { name: 'Cancel' }));
  expect(fetchMock).not.toHaveBeenCalled();
  await vi.waitFor(() => expect(account).toHaveFocus());

  await userEvent.click(account);
  await userEvent.click(await screen.findByRole('menuitem', { name: 'Log out' }));
  await userEvent.click(
    within(await screen.findByRole('alertdialog')).getByRole('button', { name: 'Log out' }),
  );
  await vi.waitFor(() => expect(router.replace).toHaveBeenCalledWith('/sign-in'));
  expect(sent()).toEqual([['POST', '/api/v1/auth/sign-out', undefined]]);
});

it('offers people who only use Google a link to set a password', async () => {
  fetchMock.mockImplementation(async () =>
    Response.json({ next_step: 'check_email' }, { status: 202 }),
  );
  render(
    <Providers>
      <Settings user={{ ...user, password_changed_on: null }} preferences={preferences} />
    </Providers>,
  );
  expect(screen.queryByRole('button', { name: 'Change password' })).toBeNull();
  expect(screen.getByText(/You sign in with Google/)).toBeVisible();
  await press('Email me a link');
  expect(await screen.findByText('Check your inbox for a link to set a password.')).toBeVisible();
  expect(sent()).toEqual([['POST', '/api/v1/auth/forgot-password', { email: user.email }]]);
});

it('exports my data after the password, under the API’s name for it', async () => {
  const createObjectURL = vi.fn(() => 'blob:zip');
  vi.stubGlobal('URL', Object.assign(URL, { createObjectURL, revokeObjectURL: vi.fn() }));
  const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {});
  fetchMock
    .mockResolvedValueOnce(
      failure(422, 'VALIDATION_FAILED', 'Check the fields.', {
        current_password: 'That password is not right.',
      }),
    )
    .mockResolvedValueOnce(
      new Response('PK', {
        headers: {
          'content-type': 'application/zip',
          'content-disposition': 'attachment; filename="spendnice-data-2026-12-28.zip"',
        },
      }),
    );
  render(page());
  await press('Export');
  await press('Download');
  expect(screen.getByLabelText('Current password')).toBeInvalid();
  expect(fetchMock).not.toHaveBeenCalled();

  await type('Current password', 'wrong password');
  await press('Download');
  expect(await screen.findByText('That password is not right.')).toBeVisible();
  expect(screen.getByRole('dialog', { name: 'Export my data' })).toBeVisible();

  await press('Download');
  await vi.waitFor(() => expect(click).toHaveBeenCalled());
  expect((click.mock.contexts[0] as HTMLAnchorElement).download).toBe(
    'spendnice-data-2026-12-28.zip',
  );
  expect(await screen.findByText('Your data is downloading.')).toBeVisible();
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  expect(sent()[1]).toEqual([
    'POST',
    '/api/v1/exports/my-data',
    { current_password: 'wrong password' },
  ]);
  click.mockRestore();
});

it('says when exporting is refused', async () => {
  fetchMock.mockResolvedValue(
    failure(429, 'RATE_LIMITED', 'Too many exports. Try again in a while.'),
  );
  render(page());
  await press('Export');
  await type('Current password', 'old password');
  await press('Download');
  expect(await screen.findByText('Too many exports. Try again in a while.')).toBeVisible();
  expect(screen.getByRole('dialog', { name: 'Export my data' })).toBeVisible();
});

it('deletes the account only once DELETE is typed, then leaves the app', async () => {
  fetchMock.mockResolvedValue(new Response(null, { status: 204 }));
  render(page());
  await press('Delete account');
  await type('Current password', 'old password');
  await type('Type DELETE to confirm', 'delete');
  await press('Delete my account');
  expect(await screen.findByText('Type DELETE to confirm.')).toBeVisible();
  expect(fetchMock).not.toHaveBeenCalled();

  await userEvent.clear(screen.getByLabelText('Type DELETE to confirm'));
  await type('Type DELETE to confirm', 'DELETE');
  await press('Delete my account');
  await vi.waitFor(() => expect(router.replace).toHaveBeenCalledWith('/sign-in'));
  expect(await screen.findByText('Your account has been deleted.')).toBeVisible();
  expect(sent()).toEqual([
    ['DELETE', '/api/v1/auth/me', { current_password: 'old password', confirmation: 'DELETE' }],
  ]);
});

it('keeps the account when the password is wrong', async () => {
  fetchMock.mockResolvedValue(
    failure(422, 'VALIDATION_FAILED', 'Check the fields.', {
      current_password: 'That password is not right.',
    }),
  );
  render(page());
  await press('Delete account');
  await type('Current password', 'wrong password');
  await type('Type DELETE to confirm', 'DELETE');
  await press('Delete my account');
  expect(await screen.findByText('That password is not right.')).toBeVisible();
  expect(router.replace).not.toHaveBeenCalled();
});

it('asks people who only use Google to add a password before exporting or deleting', async () => {
  render(
    <Providers>
      <Settings user={{ ...user, password_changed_on: null }} preferences={preferences} />
    </Providers>,
  );
  await press('Delete account');
  const dialog = within(screen.getByRole('dialog', { name: 'Delete my account' }));
  expect(dialog.getByText(/add a password first/)).toBeVisible();
  expect(dialog.queryByLabelText('Current password')).toBeNull();
  expect(dialog.getByRole('button', { name: 'Email me a link' })).toBeVisible();
  await userEvent.click(dialog.getByRole('button', { name: 'Cancel' }));
  await press('Export');
  expect(screen.queryByLabelText('Current password')).toBeNull();
});
