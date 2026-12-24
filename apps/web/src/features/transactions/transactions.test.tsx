import { act, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, expect, it, vi } from 'vitest';

import { toastStore } from '@/lib/toast';
import { Providers } from '@/components/layout/Providers';
import { todayIn } from '@/lib/dates';

import { AddTransactionButton, AddTransactionMenu } from '.';
import { categories, failure, fakeApi, saved, savedWrite } from './testing';

const router = vi.hoisted(() => ({ refresh: vi.fn(), replace: vi.fn(), push: vi.fn() }));
vi.mock('next/navigation', () => ({ useRouter: () => router }));

const { fetchMock, answer, reset, writes } = fakeApi();
beforeEach(reset);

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

/** The first suggestion offered under a description box. */
const suggestionsFor = (input: HTMLElement) =>
  document.getElementById(input.getAttribute('list') ?? '')?.querySelector('option');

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
  await vi.waitFor(() => expect(suggestionsFor(description)).toHaveValue('Swiggy'));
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
  await vi.waitFor(() => expect(suggestionsFor(description)).toHaveValue('Swiggy'));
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

it('opens the same dialog from an empty page, and gives the focus back there', async () => {
  render(
    <Providers>
      <AddTransactionMenu />
      <AddTransactionButton />
    </Providers>,
  );
  const button = screen.getByRole('button', { name: 'Add a transaction' });
  await userEvent.click(button);
  const dialog = await screen.findByRole('dialog', { name: 'Add transaction' });
  expect(within(dialog).getByRole('tab', { name: 'Manual entry' })).toHaveAttribute(
    'aria-selected',
    'true',
  );
  await userEvent.keyboard('{Escape}');
  expect(screen.queryByRole('dialog')).toBeNull();
  expect(button).toHaveFocus();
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
  // The form stays open for the next entry, so going to Budget closes it.
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
});
