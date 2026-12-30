import { act, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, expect, it, vi } from 'vitest';

import type { TransactionDetails } from '@/api';
import { toastStore } from '@/lib/toast';
import { Providers } from '@/components/layout/Providers';

import { showTransactions, TransactionsCard } from '.';
import { failure, fakeApi, saved, savedWrite } from './testing';

const router = vi.hoisted(() => ({ refresh: vi.fn(), replace: vi.fn(), push: vi.fn() }));
vi.mock('next/navigation', () => ({ useRouter: () => router }));

const { answer, reset, writes, reads, bodies } = fakeApi();

const salary: TransactionDetails = {
  ...saved,
  id: 't2',
  type: 'income',
  category_id: 'salary',
  amount_paise: 15000000,
  payment_method: null,
  source: 'bank_upload',
};
const cardBill: TransactionDetails = {
  ...saved,
  id: 't3',
  type: 'transfer',
  category_id: 'card_bill',
  amount_paise: 1250050,
  attachment: {
    id: 'a1',
    mime_type: 'application/pdf',
    size_bytes: 100,
    url: '/api/v1/attachments/a1',
  },
};
/** A page of the list, numbered as asked. */
const page =
  (items: TransactionDetails[], total = items.length) =>
  (url: URL) =>
    Response.json({ items, total, page: Number(url.searchParams.get('page')), page_size: 10 });

beforeEach(() => {
  reset();
  answer('GET', '/transactions', page([saved, salary, cardBill]));
});

async function showCard() {
  const view = render(
    <Providers>
      <TransactionsCard recorded={1250} />
    </Providers>,
  );
  expect(screen.getByText('1,250 recorded in all')).toBeVisible();
  expect(screen.queryByRole('table')).toBeNull();
  await userEvent.click(screen.getByRole('button', { name: 'Show transactions' }));
  await screen.findByRole('table');
  return view;
}
it('opens filtered to a category when another part of the page asks', async () => {
  render(
    <Providers>
      <TransactionsCard recorded={3} dateFrom="2026-11-01" dateTo="2026-11-30" />
    </Providers>,
  );
  act(() => showTransactions('food'));
  await screen.findByRole('table');
  expect(screen.getByRole('button', { name: 'Hide transactions' })).toHaveAttribute(
    'aria-expanded',
    'true',
  );
  expect(reads('/transactions')).toEqual([
    {
      category_id: 'food',
      date_from: '2026-11-01',
      date_to: '2026-11-30',
      sort: 'newest',
      page: '1',
    },
  ]);
  await waitFor(() =>
    expect(screen.getByText('Transactions').closest('[tabindex="-1"]')).toHaveFocus(),
  );

  // Asking again starts the list afresh, with the new category.
  act(() => showTransactions('groceries'));
  await waitFor(() =>
    expect(reads('/transactions').at(-1)).toMatchObject({ category_id: 'groceries' }),
  );
});

// Rows are named for their buttons by category, amount and date.
const LUNCH = 'Food & Dining, ₹450, 11 Dec 2026';
const SALARY = 'Salary, ₹1,50,000, 11 Dec 2026';
const CARD_BILL = 'Credit card bill, ₹12,500.50, 11 Dec 2026';
const row = (name: string) =>
  screen.getByRole('button', { name: `Edit ${name}` }).closest('tr') as HTMLElement;

it('stays closed until asked, then lists transactions as the API sent them', async () => {
  await showCard();
  expect(reads('/transactions')).toEqual([{ sort: 'newest', page: '1' }]);
  expect(within(row(LUNCH)).getByText('−₹450')).toHaveClass('text-expense');
  expect(within(row(SALARY)).getByText('+₹1,50,000')).toHaveClass('text-income');
  expect(within(row(SALARY)).getByText('Bank upload')).toBeVisible();
  // Transfers are neither + nor −.
  expect(within(row(CARD_BILL)).getByText('₹12,500.50')).toHaveClass('text-transfer');
  expect(within(row(CARD_BILL)).getByText('Transfer')).toBeVisible();
  expect(within(row(LUNCH)).getByText('11 Dec 2026')).toBeVisible();
  expect(within(row(LUNCH)).getByText('Food & Dining')).toBeVisible();
  expect(screen.getByRole('link', { name: `Receipt for ${CARD_BILL}` })).toHaveAttribute(
    'href',
    '/api/v1/attachments/a1',
  );
  expect(screen.getByText('Showing 1–3 of 3')).toBeVisible();
  // Descriptions are gone, and so is searching by them.
  expect(screen.queryByRole('columnheader', { name: 'Description' })).toBeNull();
  expect(screen.queryByLabelText('Search')).toBeNull();
});

it('filters and sorts, sending only what was chosen, from the first page', async () => {
  answer('GET', '/transactions', page([saved], 25));
  await showCard();
  await userEvent.click(screen.getByRole('button', { name: 'Next page' }));
  await screen.findByText('Page 2 of 3');
  await userEvent.selectOptions(screen.getByLabelText('Type'), 'Expense');
  await userEvent.selectOptions(screen.getByLabelText('Sort by'), 'Largest amount');
  await vi.waitFor(() =>
    expect(reads('/transactions').at(-1)).toEqual({
      type: 'expense',
      sort: 'largest',
      page: '1',
    }),
  );
  // Never the text "null" for an empty filter.
  expect(reads('/transactions').flatMap(Object.values)).not.toContain('null');
});

it('steps back a page when its last row has gone', async () => {
  answer('GET', '/transactions', page([saved], 11));
  await showCard();
  await userEvent.click(screen.getByRole('button', { name: 'Next page' }));
  // Someone deleted the eleventh elsewhere: page 2 is empty now.
  answer('GET', '/transactions', (url) =>
    url.searchParams.get('page') === '2' ? page([], 10)(url) : page([saved], 10)(url),
  );
  await userEvent.click(screen.getByRole('button', { name: 'Previous page' }));
  await userEvent.click(screen.getByRole('button', { name: 'Next page' }));
  await vi.waitFor(() => expect(reads('/transactions').at(-1)?.page).toBe('1'));
});

it('says when nothing matches, and clears the filters', async () => {
  await showCard();
  answer('GET', '/transactions', page([], 0));
  await userEvent.selectOptions(screen.getByLabelText('Type'), 'Income');
  expect(await screen.findByText('No transactions match these filters')).toBeVisible();
  expect(screen.getByText('Try other filters or a wider date range.')).toBeVisible();
  answer('GET', '/transactions', page([saved]));
  await userEvent.click(screen.getAllByRole('button', { name: 'Clear filters' })[0]!);
  expect(await screen.findByRole('table')).toBeVisible();
  expect(screen.getByLabelText('Type')).toHaveValue('');
});

it('shows a refused date range by the dates, not as a failure', async () => {
  await showCard();
  answer('GET', '/transactions', () =>
    // As the API sends it: the reason on the query, and a general message.
    failure(
      422,
      'VALIDATION_FAILED',
      { query: 'The start date must be on or before the end date.' },
      'Check the highlighted fields.',
    ),
  );
  fireEvent.change(screen.getByLabelText('From'), { target: { value: '2026-12-20' } });
  expect(
    await screen.findByText('The start date must be on or before the end date.'),
  ).toBeVisible();
  expect(screen.queryByRole('button', { name: 'Try again' })).toBeNull();
  expect(screen.getByRole('button', { name: 'Export CSV' })).toBeDisabled();
});

it('offers Try again when the list cannot load', async () => {
  answer('GET', '/transactions', () => failure(503, 'SERVICE_UNAVAILABLE', {}, 'Busy.'));
  render(
    <Providers>
      <TransactionsCard />
    </Providers>,
  );
  await userEvent.click(screen.getByRole('button', { name: 'Show transactions' }));
  expect(
    await screen.findByText(/couldn.t load your transactions/, {}, { timeout: 8000 }),
  ).toBeVisible();
  answer('GET', '/transactions', page([saved]));
  await userEvent.click(screen.getByRole('button', { name: 'Try again' }));
  expect(await screen.findByRole('table')).toBeVisible();
}, 15_000);

it('edits only what changed, with the amount filled in as typed', async () => {
  answer('PATCH', '/transactions/t1', () =>
    Response.json(savedWrite({ ...saved, amount_paise: 50000 })),
  );
  await showCard();
  await userEvent.click(screen.getByRole('button', { name: `Edit ${LUNCH}` }));
  const dialog = within(await screen.findByRole('dialog', { name: 'Edit transaction' }));
  const amount = await dialog.findByLabelText('Amount');
  expect(amount).toHaveValue('450');
  await userEvent.clear(amount);
  await userEvent.type(amount, '500');
  await userEvent.click(dialog.getByRole('button', { name: 'Save changes' }));
  expect(await screen.findByText('Transaction updated')).toBeVisible();
  expect(writes()).toEqual(['PATCH /api/v1/transactions/t1']);
  expect(bodies()).toEqual([{ amount: '500' }]);
  expect(screen.queryByRole('dialog')).toBeNull();
  expect(screen.getByRole('button', { name: `Edit ${LUNCH}` })).toHaveFocus();
});

it('edits an income, which has no payment method', async () => {
  answer('PATCH', '/transactions/t2', () => Response.json(savedWrite(salary)));
  await showCard();
  await userEvent.click(screen.getByRole('button', { name: `Edit ${SALARY}` }));
  const dialog = within(await screen.findByRole('dialog', { name: 'Edit transaction' }));
  const amount = await dialog.findByLabelText('Amount');
  expect(dialog.queryByLabelText('Payment method')).not.toBeInTheDocument();
  await userEvent.clear(amount);
  await userEvent.type(amount, '160000');
  await userEvent.click(dialog.getByRole('button', { name: 'Save changes' }));
  await vi.waitFor(() => expect(bodies()).toEqual([{ amount: '160000' }]));
});

it('gives an income made an expense a payment method', async () => {
  answer('PATCH', '/transactions/t2', () => Response.json(savedWrite()));
  await showCard();
  await userEvent.click(screen.getByRole('button', { name: `Edit ${SALARY}` }));
  const dialog = within(await screen.findByRole('dialog', { name: 'Edit transaction' }));
  await userEvent.click(await dialog.findByRole('radio', { name: 'Expense' }));
  await userEvent.selectOptions(dialog.getByLabelText('Category'), 'food');
  expect(dialog.getByLabelText('Payment method')).toHaveValue('upi');
  await userEvent.click(dialog.getByRole('button', { name: 'Save changes' }));
  await vi.waitFor(() =>
    expect(bodies()).toEqual([{ type: 'expense', category_id: 'food', payment_method: 'upi' }]),
  );
});

it('shows a name typed for Others in place of the category, and edits it', async () => {
  const gift: TransactionDetails = { ...saved, id: 't4', category_id: 'oth', other_name: 'Gift' };
  answer('GET', '/transactions', page([gift]));
  answer('PATCH', '/transactions/t4', () => Response.json(savedWrite(gift)));
  await showCard();
  const name = 'Gift, ₹450, 11 Dec 2026';
  expect(within(screen.getByRole('table')).getByText('Gift')).toBeVisible();
  await userEvent.click(screen.getByRole('button', { name: `Edit ${name}` }));
  const dialog = within(await screen.findByRole('dialog', { name: 'Edit transaction' }));
  const field = await dialog.findByLabelText(/Category name/);
  expect(field).toHaveValue('Gift');
  await userEvent.type(field, ' card');
  await userEvent.click(dialog.getByRole('button', { name: 'Save changes' }));
  await vi.waitFor(() => expect(bodies()).toEqual([{ other_name: 'Gift card' }]));
});

it('makes a transaction a transfer, which needs a transfer category', async () => {
  answer('PATCH', '/transactions/t1', () => Response.json(savedWrite()));
  await showCard();
  await userEvent.click(screen.getByRole('button', { name: `Edit ${LUNCH}` }));
  const dialog = within(await screen.findByRole('dialog', { name: 'Edit transaction' }));
  await userEvent.click(await dialog.findByRole('radio', { name: 'Transfer' }));
  await userEvent.click(dialog.getByRole('button', { name: 'Save changes' }));
  expect(await dialog.findByText('Choose a category.')).toBeVisible();
  await userEvent.selectOptions(dialog.getByLabelText('Category'), 'card_bill');
  await userEvent.click(dialog.getByRole('button', { name: 'Save changes' }));
  await vi.waitFor(() =>
    expect(bodies()).toEqual([{ type: 'transfer', category_id: 'card_bill' }]),
  );
});

it('views, replaces and removes a receipt from the edit dialog', async () => {
  answer('POST', '/transactions/t3/attachment', () => Response.json(cardBill));
  answer('DELETE', '/transactions/t3/attachment', () => new Response(null, { status: 204 }));
  await showCard();
  await userEvent.click(screen.getByRole('button', { name: `Edit ${CARD_BILL}` }));
  const dialog = within(await screen.findByRole('dialog', { name: 'Edit transaction' }));
  expect(await dialog.findByRole('link', { name: 'View receipt' })).toHaveAttribute(
    'href',
    '/api/v1/attachments/a1',
  );
  await userEvent.upload(
    dialog.getByLabelText('Receipt or bill'),
    new File(['%PDF-1.7'], 'new.pdf', { type: 'application/pdf' }),
  );
  expect(await screen.findByText('Receipt replaced')).toBeVisible();
  await userEvent.click(dialog.getByRole('button', { name: 'Remove' }));
  expect(await screen.findByText('Receipt removed')).toBeVisible();
  expect(writes()).toEqual([
    'POST /api/v1/transactions/t3/attachment',
    'DELETE /api/v1/transactions/t3/attachment',
  ]);
});

it('asks before deleting, and Undo works even once the card has gone', async () => {
  answer('DELETE', '/transactions/t1', () => new Response(null, { status: 204 }));
  answer('POST', '/transactions/t1/restore', () => Response.json(saved));
  const view = await showCard();
  await userEvent.click(screen.getByRole('button', { name: `Delete ${LUNCH}` }));
  const confirm = within(await screen.findByRole('alertdialog'));
  expect(confirm.getByText(/Food & Dining · ₹450 · 11 Dec 2026/)).toBeVisible();
  await userEvent.click(confirm.getByRole('button', { name: 'Delete' }));
  const undo = await screen.findByRole('button', { name: 'Undo' });
  expect(screen.queryByRole('alertdialog')).toBeNull();
  expect(screen.getByLabelText('Sort by')).toHaveFocus();

  // The last transaction deleted: Wallet View swaps the card for its empty state.
  view.rerender(<Providers>{null}</Providers>);
  await userEvent.click(undo);
  expect(await screen.findByText('Transaction restored')).toBeVisible();
  expect(writes()).toEqual([
    'DELETE /api/v1/transactions/t1',
    'POST /api/v1/transactions/t1/restore',
  ]);
});

it('exports what is shown, without paging, under the API’s name for it', async () => {
  const createObjectURL = vi.fn(() => 'blob:csv');
  vi.stubGlobal('URL', Object.assign(URL, { createObjectURL, revokeObjectURL: vi.fn() }));
  const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {});
  answer(
    'GET',
    '/exports/transactions.csv',
    () =>
      new Response('Date\n', {
        headers: {
          'content-type': 'text/csv; charset=utf-8',
          'content-disposition': 'attachment; filename="spendnice-transactions-2026-12-21.csv"',
        },
      }),
  );
  await showCard();
  await userEvent.selectOptions(screen.getByLabelText('Source'), 'Manual');
  await userEvent.click(screen.getByRole('button', { name: 'Export CSV' }));
  await vi.waitFor(() => expect(click).toHaveBeenCalled());
  expect(reads('/exports/transactions.csv')).toEqual([{ source: 'manual', sort: 'newest' }]);
  const link = click.mock.contexts[0] as HTMLAnchorElement;
  expect(link.download).toBe('spendnice-transactions-2026-12-21.csv');
});

it('says when exporting is refused', async () => {
  answer('GET', '/exports/transactions.csv', () =>
    failure(429, 'RATE_LIMITED', {}, 'Too many exports. Try again in a while.'),
  );
  await showCard();
  await userEvent.click(screen.getByRole('button', { name: 'Export CSV' }));
  expect(await screen.findByText('Too many exports. Try again in a while.')).toBeVisible();
});

it('says when an edit makes a large expense', async () => {
  answer('PATCH', '/transactions/t1', () =>
    Response.json(
      savedWrite(
        { ...saved, amount_paise: 600_000 },
        {
          large_expense: {
            amount_paise: 600_000,
            threshold_paise: 500_000,
            title: 'Large expense',
            message: '₹6,000 on Food & Dining.',
          },
        },
      ),
    ),
  );
  await showCard();
  await userEvent.click(screen.getByRole('button', { name: `Edit ${LUNCH}` }));
  const dialog = within(await screen.findByRole('dialog', { name: 'Edit transaction' }));
  const amount = await dialog.findByLabelText('Amount');
  await userEvent.clear(amount);
  await userEvent.type(amount, '6000');
  await userEvent.click(dialog.getByRole('button', { name: 'Save changes' }));
  await vi.waitFor(() =>
    expect(toastStore.getSnapshot().map(({ title }) => title)).toEqual([
      'Transaction updated',
      'Large expense',
    ]),
  );
});
