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
  password_changed_on: null,
  theme: 'system',
};
const filled: ProfileDetails = {
  full_name: 'Ananya Iyer',
  phone: '9876543210',
  city: 'Bengaluru',
  household_type: 'young_professional',
  timezone: 'Asia/Kolkata',
  member_since: '2026-12-01',
};
const bare: ProfileDetails = { ...filled, phone: null, city: null, household_type: null };

const fetchMock = vi.fn<typeof fetch>();
beforeEach(() => {
  fetchMock.mockReset();
  fetchMock.mockImplementation(async () => Response.json(filled));
  vi.stubGlobal('fetch', fetchMock);
});
const show = (profile: ProfileDetails, me = user) =>
  render(
    <Providers>
      <Profile user={me} profile={profile} />
    </Providers>,
  );
const press = (name: string) => userEvent.click(screen.getByRole('button', { name }));
const sent = () =>
  fetchMock.mock.calls.map(([, init]) => JSON.parse(String(init?.body)) as unknown);

it('shows the details, formatted', () => {
  show(filled);
  expect(screen.getByText('+91 98765 43210')).toBeVisible();
  expect(screen.getByText('Young working professional · Bengaluru')).toBeVisible();
  expect(screen.getByText('01 Dec 2026')).toBeVisible();
  expect(screen.getByText('Verified')).toBeVisible();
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
