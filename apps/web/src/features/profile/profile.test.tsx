import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, expect, it, vi } from 'vitest';

import type { Me, ProfileDetails } from '@/api';
import { Providers } from '@/components/layout/Providers';

import { Profile } from '.';

vi.mock('next/navigation', () => ({ useRouter: () => ({ refresh: vi.fn(), replace: vi.fn() }) }));

const user: Me = {
  id: 'u',
  full_name: 'Ananya Iyer',
  email: 'a@example.com',
  is_email_verified: true,
  password_changed_on: '2026-12-01',
  theme: 'system',
  pending_email: null,
  photo_url: null,
};
const filled: ProfileDetails = {
  full_name: 'Ananya Iyer',
  phone: '9876543210',
  city: 'Bengaluru',
  household_type: 'young_professional',
  timezone: 'Asia/Kolkata',
  photo_url: null,
  member_since: '2026-12-01',
};
const bare: ProfileDetails = { ...filled, phone: null, city: null, household_type: null };

const fetchMock = vi.fn<typeof fetch>();
beforeEach(() => {
  fetchMock.mockReset();
  fetchMock.mockImplementation(async () => Response.json(filled));
  vi.stubGlobal('fetch', fetchMock);
});
const none = { transactions_recorded: 0, months_tracked: 0 };
const show = (profile: ProfileDetails, me = user, stats = none) =>
  render(
    <Providers>
      <Profile user={me} profile={profile} stats={stats} maxPhotoBytes={2 * 1024 * 1024} />
    </Providers>,
  );
const press = (name: string) => userEvent.click(screen.getByRole('button', { name }));
const sent = () =>
  fetchMock.mock.calls.map(([, init]) => JSON.parse(String(init?.body)) as unknown);
const sentTo = () => fetchMock.mock.calls.map(([url, init]) => `${init?.method} ${String(url)}`);
const failure = (status: number, code: string, field_errors = {}) =>
  Response.json({ error: { code, message: 'No', field_errors, request_id: 'r' } }, { status });
const photo = (bytes: number, type = 'image/jpeg') =>
  new File([new Uint8Array(bytes)], 'me.jpg', { type });

it('shows the details, formatted', () => {
  show(filled);
  expect(screen.getByText('+91 98765 43210')).toBeVisible();
  expect(screen.getByText('Young working professional · Bengaluru')).toBeVisible();
  expect(screen.getByText('01 Dec 2026')).toBeVisible();
  expect(screen.getByText('Verified')).toBeVisible();
});

it('counts transactions once there are some', () => {
  show(filled);
  expect(screen.queryByText('Transactions recorded')).toBeNull();
  show(filled, user, { transactions_recorded: 1250, months_tracked: 4 });
  expect(screen.getByText('1,250')).toBeVisible();
  expect(screen.getByText('Months tracked')).toBeVisible();
});

it('says what is missing for a new account', () => {
  show(bare, { ...user, is_email_verified: false });
  expect(screen.getAllByText('Not added')).toHaveLength(3);
  expect(screen.getByText('Not verified')).toBeVisible();
});

it('sends only what changed, and clears a field that was emptied', async () => {
  show(filled);
  await press('Edit profile');
  expect(screen.getByLabelText('Full name')).toHaveFocus();
  await userEvent.clear(screen.getByLabelText('City (optional)'));
  await userEvent.selectOptions(screen.getByLabelText(/describes you/), 'Choose one');
  await press('Save changes');
  expect(await screen.findByText('Profile updated')).toBeVisible();
  expect(sent()).toEqual([{ city: '', household_type: null }]);
  expect(screen.getByRole('button', { name: 'Edit profile' })).toHaveFocus();
});

it('lets a new account save without choosing a household', async () => {
  show(bare);
  await press('Edit profile');
  await userEvent.type(screen.getByLabelText('Phone number (optional)'), '98765 43210');
  await press('Save changes');
  await vi.waitFor(() => expect(sent()).toEqual([{ phone: '98765 43210' }]));
});

it('explains a wrong phone number, and forgets edits that are cancelled', async () => {
  show(filled);
  await press('Edit profile');
  const phone = screen.getByLabelText('Phone number (optional)');
  await userEvent.clear(phone);
  await userEvent.type(phone, '12345');
  await press('Save changes');
  expect(phone).toBeInvalid();
  expect(fetchMock).not.toHaveBeenCalled();
  await press('Cancel');
  await press('Edit profile');
  expect(screen.getByLabelText('Phone number (optional)')).toHaveValue('98765 43210');
});

it('asks for the password to change the email, and sends that first', async () => {
  fetchMock.mockImplementationOnce(async () =>
    Response.json({ next_step: 'check_email' }, { status: 202 }),
  );
  show(filled);
  await press('Edit profile');
  expect(screen.queryByLabelText('Current password')).toBeNull();
  const email = screen.getByLabelText('Email address');
  await userEvent.clear(email);
  await userEvent.type(email, 'new@example.com');
  await userEvent.type(screen.getByLabelText('City (optional)'), ' East');
  await press('Save changes');
  expect(screen.getByLabelText('Current password')).toBeInvalid();
  expect(fetchMock).not.toHaveBeenCalled();

  await userEvent.type(screen.getByLabelText('Current password'), 'a short sentence');
  await press('Save changes');
  expect(await screen.findByText('Check your inbox to confirm your new email.')).toBeVisible();
  expect(sentTo()).toEqual(['POST /api/v1/auth/change-email', 'PATCH /api/v1/profile']);
  expect(sent()).toEqual([
    { new_email: 'new@example.com', current_password: 'a short sentence' },
    { city: 'Bengaluru East' },
  ]);
});

it('keeps the form open when the password is wrong', async () => {
  fetchMock.mockImplementationOnce(async () =>
    failure(422, 'VALIDATION_ERROR', { current_password: 'That isn’t your current password.' }),
  );
  show(filled);
  await press('Edit profile');
  const email = screen.getByLabelText('Email address');
  await userEvent.clear(email);
  await userEvent.type(email, 'new@example.com');
  await userEvent.type(screen.getByLabelText('Current password'), 'wrong one');
  await press('Save changes');
  expect(await screen.findByText('That isn’t your current password.')).toBeVisible();
  expect(sentTo()).toEqual(['POST /api/v1/auth/change-email']);
});

it('says which address is waiting to be confirmed', () => {
  show(filled, { ...user, pending_email: 'new@example.com' });
  expect(screen.getByText(/Waiting for you to confirm new@example.com/)).toBeVisible();
});

it('uploads a chosen photo, and refuses one that is too big without sending it', async () => {
  show(filled);
  expect(screen.queryByRole('button', { name: 'Change photo' })).toBeNull();
  await press('Edit profile');
  const input = screen.getByLabelText('Profile photo');
  await userEvent.upload(input, photo(3 * 1024 * 1024));
  expect(await screen.findByText('That photo is too big. Choose one under 2 MB.')).toBeVisible();
  expect(fetchMock).not.toHaveBeenCalled();

  const chosen = photo(1000);
  await userEvent.upload(input, chosen);
  expect(await screen.findByText('Photo updated')).toBeVisible();
  expect(sentTo()).toEqual(['PUT /api/v1/profile/photo']);
  expect(fetchMock.mock.calls[0]?.[1]?.body).toBe(chosen);
  expect(screen.queryByRole('button', { name: 'Remove' })).toBeNull();
});

it('shows the photo, which can be removed', async () => {
  fetchMock.mockImplementation(async () => new Response(null, { status: 204 }));
  const { container } = show({ ...filled, photo_url: '/api/v1/profile/photo?v=1' });
  expect(container.querySelector('img')?.getAttribute('src')).toBe('/api/v1/profile/photo?v=1');
  await press('Edit profile');
  await press('Remove');
  expect(await screen.findByText('Photo removed')).toBeVisible();
  expect(sentTo()).toEqual(['DELETE /api/v1/profile/photo']);
});

it('keeps the email as it is for people with no password yet', async () => {
  show(filled, { ...user, password_changed_on: null });
  await press('Edit profile');
  expect(screen.getByLabelText('Email address')).toHaveAttribute('readonly');
  expect(screen.getByText('To change it, first add a password in Settings.')).toBeVisible();
});
