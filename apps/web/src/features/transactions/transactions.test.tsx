import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';

import type { CategoryDetails, TransactionDetails } from '@/api';
import { Providers } from '@/components/layout/Providers';
import { todayIn } from '@/lib/dates';
import { dismissToast, toastStore } from '@/lib/toast';

import { AddTransactionMenu } from '.';

vi.mock('next/navigation', () => ({ useRouter: () => ({ refresh: vi.fn(), replace: vi.fn() }) }));

const category = (id: string, name: string, type: CategoryDetails['type']): CategoryDetails => ({
  id,
  name,
  type,
  color_token: type === 'expense' ? 'cat-food' : null,
  icon: 'utensils',
  is_essential: false,
});
const categories = [
  category('food', 'Food & Dining', 'expense'),
  category('groceries', 'Groceries', 'expense'),
  category('salary', 'Salary', 'income'),
  category('card_bill', 'Credit card bill', 'transfer'),
];
const saved: TransactionDetails = {
  id: 't1',
  date: '2026-12-11',
  description: 'Swiggy',
  type: 'expense',
  category_id: 'food',
  amount_paise: 45000,
  payment_method: 'upi',
  source: 'manual',
  attachment: null,
};
const failure = (status: number, code: string, field_errors = {}, message = 'No') =>
  Response.json({ error: { code, message, field_errors, request_id: 'r' } }, { status });

type Route = (url: string, init?: RequestInit) => Response | undefined;
const fetchMock = vi.fn<typeof fetch>();
let routes: Route[] = [];
const answer = (method: string, path: string, response: () => Response) => {
  routes.unshift((url, init) =>
    (init?.method ?? 'GET') === method && url.includes(path) ? response() : undefined,
  );
};

beforeEach(() => {
  routes = [];
  answer('GET', '/categories', () => Response.json(categories));
  answer('GET', '/config', () =>
    Response.json({
      max_statement_bytes: 10485760,
      max_attachment_bytes: 5242880,
      max_profile_photo_bytes: 2097152,
      max_transaction_paise: 1000000000,
      earliest_transaction_date: '2026-09-01',
      google_sign_in: false,
    }),
  );
  answer('GET', '/profile', () => Response.json({ timezone: 'Asia/Kolkata' }));
  answer('GET', '/transactions/suggestions', () => Response.json([]));
  answer('POST', '/transactions', () => Response.json(saved, { status: 201 }));
  fetchMock.mockReset();
  fetchMock.mockImplementation(async (input, init) => {
    const url = String(input);
    for (const route of routes) {
      const response = route(url, init);
      if (response) return response;
    }
    throw new Error(`No answer for ${init?.method ?? 'GET'} ${url}`);
  });
  vi.stubGlobal('fetch', fetchMock);
});
afterEach(() => toastStore.getSnapshot().forEach(({ id }) => dismissToast(id)));

const writes = () =>
  fetchMock.mock.calls
    .filter(([, init]) => init?.method && init.method !== 'GET')
    .map(([url, init]) => `${init?.method} ${new URL(String(url), 'http://x').pathname}`);
const sentBody = () => {
  const call = fetchMock.mock.calls.find(([, init]) => init?.method === 'POST');
  return JSON.parse(String(call?.[1]?.body)) as unknown;
};

async function openForm() {
  render(
    <Providers>
      <AddTransactionMenu />
    </Providers>,
  );
  const trigger = screen.getByRole('button', { name: 'Add transaction' });
  trigger.focus();
  await userEvent.keyboard('{Enter}');
  await userEvent.click(await screen.findByRole('menuitem', { name: /Manual entry/ }));
  return within(await screen.findByRole('dialog', { name: 'Add transaction' }));
}
const field = async (dialog: ReturnType<typeof within>, label: string | RegExp) =>
  dialog.findByLabelText(label);

async function fillIn(dialog: ReturnType<typeof within>) {
  await userEvent.type(await field(dialog, 'Amount'), '450');
  // By value: the option's text is HTML, where & is &amp;.
  await userEvent.selectOptions(dialog.getByLabelText('Category'), 'food');
  await userEvent.type(dialog.getByLabelText('Description or merchant'), 'Swiggy');
}

it('shows every problem at once and focuses the first', async () => {
  const dialog = await openForm();
  await userEvent.click(await dialog.findByRole('button', { name: 'Save transaction' }));
  expect(await dialog.findByText('Enter an amount.')).toBeVisible();
  expect(dialog.getByText('Choose a category.')).toBeVisible();
  expect(dialog.getByText('Add a short description so you recognise it later.')).toBeVisible();
  expect(dialog.getByLabelText('Amount')).toHaveFocus();
  expect(writes()).toEqual([]);
});

it('explains an amount it cannot read', async () => {
  // The browser only checks that there is one; the API reads the number.
  answer('POST', '/transactions', () =>
    failure(422, 'VALIDATION_ERROR', { amount: 'Enter an amount like 450 or 450.50.' }),
  );
  const dialog = await openForm();
  await fillIn(dialog);
  await userEvent.type(dialog.getByLabelText('Amount'), '.3.4');
  await userEvent.click(dialog.getByRole('button', { name: 'Save transaction' }));
  expect(await dialog.findByText('Enter an amount like 450 or 450.50.')).toBeVisible();
  expect(dialog.getByLabelText('Amount')).toHaveFocus();
});

it('saves, says what was saved, and gets ready for the next one', async () => {
  answer('POST', '/transactions', () =>
    Response.json({ ...saved, payment_method: 'cash' }, { status: 201 }),
  );
  const dialog = await openForm();
  // Today, in the person's time zone.
  expect(await field(dialog, 'Date')).toHaveValue(todayIn('Asia/Kolkata'));
  await fillIn(dialog);
  await userEvent.selectOptions(dialog.getByLabelText('Payment method'), 'Cash');
  await userEvent.clear(dialog.getByLabelText('Date'));
  await userEvent.type(dialog.getByLabelText('Date'), '2026-12-11');
  await userEvent.click(dialog.getByRole('button', { name: 'Save transaction' }));

  expect(
    await screen.findByText('Transaction saved · −₹450 · Food & Dining · 11 Dec 2026'),
  ).toBeVisible();
  expect(sentBody()).toEqual({
    type: 'expense',
    amount: '450',
    category_id: 'food',
    date: '2026-12-11',
    description: 'Swiggy',
    payment_method: 'cash',
  });
  const amount = dialog.getByLabelText('Amount');
  await vi.waitFor(() => expect(amount).toHaveFocus());
  expect(amount).toHaveValue('');
  expect(dialog.getByLabelText('Category')).toHaveValue('');
  expect(dialog.getByLabelText('Payment method')).toHaveValue('cash');
  expect(dialog.getByLabelText('Date')).toHaveValue('2026-12-11');
});

it('undoes a save, even after the dialog is closed', async () => {
  answer('DELETE', '/transactions/t1', () => new Response(null, { status: 204 }));
  const dialog = await openForm();
  await fillIn(dialog);
  await userEvent.click(dialog.getByRole('button', { name: 'Save transaction' }));
  const undo = await screen.findByRole('button', { name: 'Undo' });
  await userEvent.click(dialog.getByRole('button', { name: 'Close' }));
  await userEvent.click(undo);
  expect(await screen.findByText('Transaction removed')).toBeVisible();
  expect(writes()).toEqual(['POST /api/v1/transactions', 'DELETE /api/v1/transactions/t1']);
});

it('shows the API’s word on a field, such as a date in the future', async () => {
  answer('POST', '/transactions', () =>
    failure(422, 'VALIDATION_ERROR', { date: 'Date can’t be in the future.' }),
  );
  const dialog = await openForm();
  await fillIn(dialog);
  await userEvent.click(dialog.getByRole('button', { name: 'Save transaction' }));
  expect(await dialog.findByText('Date can’t be in the future.')).toBeVisible();
  expect(dialog.getByLabelText('Date')).toHaveFocus();
  expect(dialog.getByLabelText('Amount')).toHaveValue('450');
});

it('offers the categories of the chosen type, and forgets one that no longer fits', async () => {
  const dialog = await openForm();
  const select = await field(dialog, 'Category');
  const names = () =>
    within(select)
      .getAllByRole('option')
      .map((option) => option.textContent);
  expect(names()).toEqual(['Choose a category', 'Food & Dining', 'Groceries']);
  await userEvent.selectOptions(select, 'Groceries');
  await userEvent.click(dialog.getByRole('radio', { name: 'Income' }));
  expect(names()).toEqual(['Choose a category', 'Salary']);
  expect(select).toHaveValue('');
  expect(dialog.getByLabelText('Description or payer')).toBeVisible();
});

it('suggests a known merchant’s category', async () => {
  answer('GET', '/transactions/suggestions', () =>
    Response.json([{ description: 'Swiggy', category_id: 'food' }]),
  );
  const dialog = await openForm();
  const description = await field(dialog, 'Description or merchant');
  await userEvent.type(description, 'Swi');
  await vi.waitFor(() =>
    expect(document.querySelector('#merchant-suggestions option')).toHaveValue('Swiggy'),
  );
  await userEvent.clear(description);
  await userEvent.type(description, 'Swiggy');
  expect(dialog.getByLabelText('Category')).toHaveValue('food');
});

it('keeps a category the person chose over a suggestion', async () => {
  answer('GET', '/transactions/suggestions', () =>
    Response.json([{ description: 'Swiggy', category_id: 'food' }]),
  );
  const dialog = await openForm();
  await userEvent.selectOptions(await field(dialog, 'Category'), 'Groceries');
  const description = dialog.getByLabelText('Description or merchant');
  await userEvent.type(description, 'Swi');
  await vi.waitFor(() =>
    expect(document.querySelector('#merchant-suggestions option')).toHaveValue('Swiggy'),
  );
  await userEvent.type(description, 'ggy');
  expect(dialog.getByLabelText('Category')).toHaveValue('groceries');
});

it('refuses a receipt over the limit before sending anything', async () => {
  const dialog = await openForm();
  const input = await field(dialog, 'Receipt or bill (optional)');
  await userEvent.upload(
    input,
    new File([new Uint8Array(5242881)], 'bill.pdf', { type: 'application/pdf' }),
  );
  expect(dialog.getByText('File is larger than 5 MB.')).toBeVisible();
  await fillIn(dialog);
  await userEvent.click(dialog.getByRole('button', { name: 'Save transaction' }));
  await screen.findByText(/Transaction saved/);
  expect(writes()).toEqual(['POST /api/v1/transactions']);
});

it('uploads the receipt after the save', async () => {
  answer('POST', '/transactions/t1/attachment', () => Response.json(saved));
  const dialog = await openForm();
  const input = await field(dialog, 'Receipt or bill (optional)');
  await userEvent.upload(input, new File(['%PDF-1.7'], 'bill.pdf', { type: 'application/pdf' }));
  expect(dialog.getByText('bill.pdf · uploads after saving')).toBeVisible();
  await fillIn(dialog);
  await userEvent.click(dialog.getByRole('button', { name: 'Save transaction' }));
  await vi.waitFor(() =>
    expect(writes()).toEqual([
      'POST /api/v1/transactions',
      'POST /api/v1/transactions/t1/attachment',
    ]),
  );
  expect(dialog.getByText('Photo or PDF, up to 5 MB.')).toBeVisible();
});

it('finishes a save, receipt included, after the dialog is closed', async () => {
  let release = () => {};
  const held = new Promise<void>((resolve) => (release = resolve));
  answer('POST', '/transactions/t1/attachment', () => Response.json(saved));
  const dialog = await openForm();
  const input = await field(dialog, 'Receipt or bill (optional)');
  await userEvent.upload(input, new File(['%PDF-1.7'], 'bill.pdf', { type: 'application/pdf' }));
  await fillIn(dialog);
  // The save waits until the dialog is closed.
  const answerNormally = fetchMock.getMockImplementation();
  fetchMock.mockImplementation(async (url, init) => {
    if (init?.method === 'POST' && String(url).endsWith('/transactions')) await held;
    if (!answerNormally) throw new Error('No fetch answer');
    return answerNormally(url, init);
  });
  await userEvent.click(dialog.getByRole('button', { name: 'Save transaction' }));
  await userEvent.keyboard('{Escape}');
  expect(screen.queryByRole('dialog')).toBeNull();
  release();
  expect(await screen.findByRole('button', { name: 'Undo' })).toBeVisible();
  await vi.waitFor(() =>
    expect(writes()).toEqual([
      'POST /api/v1/transactions',
      'POST /api/v1/transactions/t1/attachment',
    ]),
  );
});

it('says when the transaction saved but its receipt did not, and starts afresh', async () => {
  answer('POST', '/transactions/t1/attachment', () =>
    failure(422, 'VALIDATION_ERROR', {}, 'Choose a photo or PDF.'),
  );
  const dialog = await openForm();
  const input = await field(dialog, 'Receipt or bill (optional)');
  await userEvent.upload(input, new File(['MZ'], 'bill.pdf', { type: 'application/pdf' }));
  await fillIn(dialog);
  await userEvent.click(dialog.getByRole('button', { name: 'Save transaction' }));
  expect(
    await screen.findByText(
      "Transaction saved, but the receipt didn't upload. Choose a photo or PDF.",
    ),
  ).toBeVisible();
  expect(dialog.getByLabelText('Amount')).toHaveValue('');
});

it('clears the form', async () => {
  const dialog = await openForm();
  await fillIn(dialog);
  await userEvent.click(dialog.getByRole('button', { name: 'Clear' }));
  expect(dialog.getByLabelText('Amount')).toHaveValue('');
  expect(dialog.getByLabelText('Description or merchant')).toHaveValue('');
  expect(dialog.getByLabelText('Amount')).toHaveFocus();
});

it('says so when the form cannot load, and tries again', async () => {
  answer('GET', '/categories', () => failure(503, 'SERVICE_UNAVAILABLE'));
  const dialog = await openForm();
  // After one retry, a second later.
  expect(await dialog.findByText(/couldn.t open the form/, {}, { timeout: 3000 })).toBeVisible();
  answer('GET', '/categories', () => Response.json(categories));
  await userEvent.click(dialog.getByRole('button', { name: 'Try again' }));
  expect(await field(dialog, 'Amount')).toBeVisible();
});

it('says upload is coming', async () => {
  const dialog = await openForm();
  await userEvent.click(dialog.getByRole('tab', { name: 'Upload file' }));
  expect(await dialog.findByText('Statement upload is coming soon')).toBeVisible();
});
