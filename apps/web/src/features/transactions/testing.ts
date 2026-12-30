/** Shared by this feature's tests: a fake API that answers by method and path. */
import { vi } from 'vitest';

import type { CategoryDetails, TransactionDetails, TransactionSaved } from '@/api';
import { dismissToast, toastStore } from '@/lib/toast';

import { closeAddTransaction } from './opener';

const category = (id: string, name: string, type: CategoryDetails['type']): CategoryDetails => ({
  id,
  name,
  type,
  color_token: type === 'expense' ? 'cat-food' : null,
  icon: 'utensils',
  is_essential: false,
  takes_name: id === 'oth' || id === 'oinc',
});

export const categories = [
  category('food', 'Food & Dining', 'expense'),
  category('groceries', 'Groceries', 'expense'),
  category('oth', 'Others', 'expense'),
  category('salary', 'Salary', 'income'),
  category('oinc', 'Other income', 'income'),
  category('card_bill', 'Credit card bill', 'transfer'),
];

export const saved: TransactionDetails = {
  id: 't1',
  date: '2026-12-11',
  type: 'expense',
  category_id: 'food',
  amount_paise: 45000,
  payment_method: 'upi',
  other_name: null,
  source: 'manual',
  attachment: null,
};

/** What a create or edit returns: the transaction, and what it set off (nothing, here). */
export const savedWrite = (
  transaction: TransactionDetails = saved,
  alerts: Partial<Pick<TransactionSaved, 'breaches' | 'large_expense'>> = {},
): TransactionSaved => ({ ...transaction, breaches: [], large_expense: null, ...alerts });

export const failure = (status: number, code: string, field_errors = {}, message = 'No') =>
  Response.json({ error: { code, message, field_errors, request_id: 'r' } }, { status });

type Route = (url: string, init?: RequestInit) => Response | undefined;
type Answer = (url: URL) => Response;

/** A fetch that answers with the most recent matching `answer`, and records every call. */
export function fakeApi() {
  const fetchMock = vi.fn<typeof fetch>();
  let routes: Route[] = [];
  const answer = (method: string, path: string | RegExp, response: Answer) => {
    routes.unshift((url, init) => {
      const parsed = new URL(url, 'http://x');
      const { pathname } = parsed;
      const matches = typeof path === 'string' ? pathname.endsWith(path) : path.test(pathname);
      return (init?.method ?? 'GET') === method && matches ? response(parsed) : undefined;
    });
  };
  const reset = () => {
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
    answer('POST', '/transactions', () => Response.json(savedWrite(), { status: 201 }));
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
    // Both stores outlive a test.
    toastStore.getSnapshot().forEach(({ id }) => dismissToast(id));
    closeAddTransaction();
  };
  /** Every request but reads, as `METHOD /path`. */
  const writes = () =>
    fetchMock.mock.calls
      .filter(([, init]) => init?.method && init.method !== 'GET')
      .map(([url, init]) => `${init?.method} ${new URL(String(url), 'http://x').pathname}`);
  /** The query of each read of a path. */
  const reads = (path: string) =>
    fetchMock.mock.calls
      .map(([url, init]) => [new URL(String(url), 'http://x'), init?.method ?? 'GET'] as const)
      .filter(([url, method]) => method === 'GET' && url.pathname.endsWith(path))
      .map(([url]) => Object.fromEntries(url.searchParams));
  const bodies = () =>
    fetchMock.mock.calls
      .filter(([, init]) => typeof init?.body === 'string')
      .map(([, init]) => JSON.parse(String(init?.body)) as unknown);
  return { fetchMock, answer, reset, writes, reads, bodies };
}
