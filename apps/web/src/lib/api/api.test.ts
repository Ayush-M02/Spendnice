import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { systemConfig } from '@/api';

import { ApiError, applyFieldErrors } from './errors';
import { apiFetch } from './fetcher';
import { serverApi } from './server';

const incoming = vi.hoisted(() => new Headers());
vi.mock('next/headers', () => ({ headers: () => Promise.resolve(incoming) }));

const fetchMock = vi.fn<typeof fetch>();
beforeEach(() => vi.stubGlobal('fetch', fetchMock));
afterEach(() => fetchMock.mockReset());

const failure = (call: Promise<unknown>) =>
  call.then(
    () => expect.unreachable('the call should fail'),
    (error: unknown) => error as ApiError,
  );

const envelope = {
  error: {
    code: 'VALIDATION_FAILED',
    message: 'Check the highlighted fields.',
    field_errors: { amount: 'Enter an amount.' },
    request_id: 'req-1',
  },
} as const;

describe('apiFetch', () => {
  it('returns the JSON body', async () => {
    fetchMock.mockResolvedValue(Response.json({ ok: 1 }));
    await expect(apiFetch('/api/v1/x')).resolves.toEqual({ ok: 1 });
    expect(fetchMock).toHaveBeenCalledWith('/api/v1/x', { credentials: 'same-origin' });
  });

  it('accepts an empty response', async () => {
    const headers = { 'content-type': 'application/json' };
    fetchMock.mockResolvedValue(new Response(null, { status: 204, headers }));
    await expect(apiFetch('/api/v1/x')).resolves.toBeUndefined();
  });

  it('returns a file the API sends, with the name it gave', async () => {
    const headers = {
      'content-type': 'text/csv; charset=utf-8',
      'content-disposition': 'attachment; filename="spendnice-transactions-2026-12-21.csv"',
    };
    fetchMock.mockResolvedValue(new Response('Date,Amount\n', { headers }));
    const file = await apiFetch<File>('/api/v1/exports/transactions.csv');
    expect(file).toBeInstanceOf(File);
    expect(file.name).toBe('spendnice-transactions-2026-12-21.csv');
    expect(await file.text()).toBe('Date,Amount\n');
  });

  it('hides the details of a response that was cut off', async () => {
    const headers = { 'content-type': 'application/json' };
    fetchMock.mockResolvedValue(new Response('{"next', { headers }));
    expect(await failure(apiFetch('/api/v1/x'))).toMatchObject({
      code: 'NETWORK',
      message: 'Something went wrong. Please try again.',
    });
  });

  it('turns the error envelope into an ApiError', async () => {
    fetchMock.mockResolvedValue(Response.json(envelope, { status: 422 }));
    expect(await failure(apiFetch('/api/v1/x'))).toMatchObject({
      status: 422,
      code: 'VALIDATION_FAILED',
      message: 'Check the highlighted fields.',
      fieldErrors: { amount: 'Enter an amount.' },
      requestId: 'req-1',
    });
  });

  it.each([
    ['an empty refusal from the proxy', new Response('', { status: 413 }), 413],
    ['JSON that is not ours', Response.json({ detail: 'x' }, { status: 502 }), 502],
  ])('copes with %s', async (_, response, status) => {
    fetchMock.mockResolvedValue(response);
    const error = await failure(apiFetch('/api/v1/x'));
    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ status, message: 'Something went wrong. Please try again.' });
  });

  it('reports being offline, but lets a cancelled request stay cancelled', async () => {
    fetchMock.mockRejectedValue(new TypeError('Failed to fetch'));
    expect(await failure(apiFetch('/api/v1/x'))).toMatchObject({ status: 0, code: 'NETWORK' });

    const aborted = new DOMException('Aborted', 'AbortError');
    fetchMock.mockRejectedValue(aborted);
    expect(await failure(apiFetch('/x', { signal: AbortSignal.abort() }))).toBe(aborted);
  });
});

describe('serverApi', () => {
  it('calls the internal address with the session and request id, and nothing else', async () => {
    vi.stubEnv('API_INTERNAL_URL', 'http://api:8000');
    vi.stubEnv('NEXT_PUBLIC_APP_ORIGIN', 'http://localhost:8080');
    incoming.set('cookie', '__Host-sn_session=t');
    incoming.set('x-request-id', 'req-12345');
    incoming.set('x-forwarded-for', '6.6.6.6');
    fetchMock.mockResolvedValue(Response.json({}));

    await serverApi(systemConfig);

    const [url, init] = fetchMock.mock.calls[0]!;
    expect(url).toBe('http://api:8000/api/v1/config');
    expect(init).toMatchObject({ method: 'GET', cache: 'no-store' });
    expect(init?.headers).toEqual({ cookie: '__Host-sn_session=t', 'x-request-id': 'req-12345' });
  });
});

describe('applyFieldErrors', () => {
  const error = (field_errors: Record<string, string>) =>
    new ApiError(422, { ...envelope.error, field_errors });

  it('sets matching errors and focuses only the first', () => {
    const setError = vi.fn();
    const form = { getValues: () => ({ amount: '', date: '' }), setError } as never;
    expect(applyFieldErrors(form, error({ amount: 'A', date: 'D', other: 'O' }))).toBe(true);
    expect(setError.mock.calls).toEqual([
      ['amount', { type: 'server', message: 'A' }, { shouldFocus: true }],
      ['date', { type: 'server', message: 'D' }, { shouldFocus: false }],
    ]);
  });

  it('says when nothing on the form matches', () => {
    const form = { getValues: () => ({ amount: '' }), setError: vi.fn() } as never;
    expect(applyFieldErrors(form, error({ other: 'O' }))).toBe(false);
  });
});
