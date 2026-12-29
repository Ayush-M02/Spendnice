import { act, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, expect, it, vi } from 'vitest';

import { toastStore } from '@/lib/toast';
import { Providers } from '@/components/layout/Providers';
import { todayIn } from '@/lib/dates';

import { AddTransactionMenu } from '.';
import { categories, failure, fakeApi, saved, savedWrite } from './testing';

const router = vi.hoisted(() => ({ refresh: vi.fn(), replace: vi.fn(), push: vi.fn() }));
let pathname = '/wallet';
vi.mock('next/navigation', () => ({ useRouter: () => router, usePathname: () => pathname }));

const { fetchMock, answer, reset, writes } = fakeApi();
beforeEach(() => {
  reset();
  pathname = '/wallet';
});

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
}

it('asks for the amount, category, payment method and date only, with Clear before Save', async () => {
  const dialog = await openForm();
  await field(dialog, 'Amount');
  expect(dialog.queryByLabelText(/Description/)).not.toBeInTheDocument();
  expect(dialog.queryByLabelText(/Receipt/)).not.toBeInTheDocument();
  const buttons = dialog.getAllByRole('button', { name: /^(Clear|Save transaction)$/ });
  expect(buttons.map((button) => button.textContent)).toEqual(['Clear', 'Save transaction']);
});

it('shows every problem at once and focuses the first', async () => {
  const dialog = await openForm();
  await userEvent.click(await dialog.findByRole('button', { name: 'Save transaction' }));
  expect(await dialog.findByText('Enter an amount.')).toBeVisible();
  expect(dialog.getByText('Choose a category.')).toBeVisible();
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

it('saves, says what was saved, and closes on Wallet View', async () => {
  answer('POST', '/transactions', () =>
    Response.json(savedWrite({ ...saved, payment_method: 'cash' }), { status: 201 }),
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
    payment_method: 'cash',
  });
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
  // Already on Wallet View, which keeps its period.
  expect(router.push).not.toHaveBeenCalled();
});

it('goes to Wallet View after a save made elsewhere', async () => {
  pathname = '/budget';
  answer('POST', '/transactions', () => Response.json(savedWrite(), { status: 201 }));
  const dialog = await openForm();
  await fillIn(dialog);
  await userEvent.click(dialog.getByRole('button', { name: 'Save transaction' }));
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
  expect(router.push).toHaveBeenCalledWith('/wallet');
});

it('asks no payment method for income', async () => {
  answer('POST', '/transactions', () =>
    Response.json(
      savedWrite({ ...saved, type: 'income', category_id: 'salary', payment_method: null }),
      { status: 201 },
    ),
  );
  const dialog = await openForm();
  expect(await field(dialog, 'Payment method')).toBeVisible();
  await userEvent.click(dialog.getByRole('radio', { name: 'Income' }));
  expect(dialog.queryByLabelText('Payment method')).not.toBeInTheDocument();
  await userEvent.type(dialog.getByLabelText('Amount'), '60000');
  await userEvent.selectOptions(dialog.getByLabelText('Category'), 'salary');
  await userEvent.click(dialog.getByRole('button', { name: 'Save transaction' }));
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
  expect(sentBody()).toEqual({
    type: 'income',
    amount: '60000',
    category_id: 'salary',
    date: todayIn('Asia/Kolkata'),
  });
});

it('takes a name for Others, and shows it in place of the category', async () => {
  answer('POST', '/transactions', () =>
    Response.json(savedWrite({ ...saved, category_id: 'oth', other_name: 'Birthday gift' }), {
      status: 201,
    }),
  );
  const dialog = await openForm();
  await userEvent.type(await field(dialog, 'Amount'), '450');
  expect(dialog.queryByLabelText(/Category name/)).not.toBeInTheDocument();
  await userEvent.selectOptions(dialog.getByLabelText('Category'), 'oth');
  await userEvent.type(dialog.getByLabelText(/Category name/), 'Birthday gift');
  await userEvent.click(dialog.getByRole('button', { name: 'Save transaction' }));
  expect(
    await screen.findByText('Transaction saved · −₹450 · Birthday gift · 11 Dec 2026'),
  ).toBeVisible();
  expect(sentBody()).toMatchObject({ category_id: 'oth', other_name: 'Birthday gift' });
});

it('sends no name for a category that takes none', async () => {
  answer('POST', '/transactions', () => Response.json(savedWrite(), { status: 201 }));
  const dialog = await openForm();
  await userEvent.type(await field(dialog, 'Amount'), '450');
  await userEvent.selectOptions(dialog.getByLabelText('Category'), 'oth');
  await userEvent.type(dialog.getByLabelText(/Category name/), 'Gift');
  await userEvent.selectOptions(dialog.getByLabelText('Category'), 'food');
  await userEvent.click(dialog.getByRole('button', { name: 'Save transaction' }));
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
  expect(sentBody()).not.toHaveProperty('other_name');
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
  expect(names()).toEqual(['Choose a category', 'Food & Dining', 'Groceries', 'Others']);
  await userEvent.selectOptions(select, 'Groceries');
  await userEvent.click(dialog.getByRole('radio', { name: 'Income' }));
  expect(names()).toEqual(['Choose a category', 'Salary', 'Other income']);
  expect(select).toHaveValue('');
});

it('clears the form', async () => {
  const dialog = await openForm();
  await fillIn(dialog);
  await userEvent.click(dialog.getByRole('button', { name: 'Clear' }));
  expect(dialog.getByLabelText('Amount')).toHaveValue('');
  expect(dialog.getByLabelText('Category')).toHaveValue('');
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

it('marks upload as coming soon in the menu and the dialog', async () => {
  render(
    <Providers>
      <AddTransactionMenu />
    </Providers>,
  );
  await userEvent.click(screen.getByRole('button', { name: 'Add transaction' }));
  const upload = await screen.findByRole('menuitem', { name: /^Upload file\s*Coming soon/ });
  await userEvent.click(upload);
  const dialog = within(await screen.findByRole('dialog', { name: 'Add transaction' }));
  expect(dialog.getByRole('tab', { name: /^Upload file\s*Coming soon$/ })).toHaveAttribute(
    'aria-selected',
    'true',
  );
  expect(dialog.getByText('Statement upload is coming soon')).toBeVisible();
});

it('says when a save takes a budget over, with a way to it', async () => {
  answer('POST', '/transactions', () =>
    Response.json(
      savedWrite(saved, {
        breaches: [
          {
            category_id: 'food',
            state: 'over',
            used_percent: 112,
            title: 'Food & Dining budget crossed',
            message: 'Food & Dining is at 112% of its budget.',
          },
        ],
      }),
      { status: 201 },
    ),
  );
  const dialog = await openForm();
  await fillIn(dialog);
  await userEvent.click(dialog.getByRole('button', { name: 'Save transaction' }));
  await vi.waitFor(() =>
    expect(toastStore.getSnapshot().map(({ title }) => title)).toEqual([
      'Transaction saved · −₹450 · Food & Dining · 11 Dec 2026',
      'Food & Dining budget crossed',
    ]),
  );
  act(() => toastStore.getSnapshot()[1]!.action!.onClick());
  expect(router.push).toHaveBeenCalledWith('/budget');
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
});
