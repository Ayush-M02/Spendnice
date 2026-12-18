// @vitest-environment node
import { beforeEach, expect, it, vi } from 'vitest';

import type { ErrorCode } from '@/api';

import { ApiError } from './errors';
import { isSignedIn, serverApi } from './server';

const incoming = vi.hoisted(() => ({ cookie: '' }));
vi.mock('next/headers', () => ({
  headers: async () => new Headers({ cookie: incoming.cookie, 'x-request-id': 'r1' }),
  cookies: async () => ({ has: (name: string) => incoming.cookie.startsWith(`${name}=`) }),
}));
vi.mock('next/navigation', () => ({
  redirect: (path: string) => {
    throw new Error(`redirect ${path}`);
  },
}));
vi.mock('@/lib/env', () => ({ loadEnv: () => ({ API_INTERNAL_URL: 'http://api:8000' }) }));

const fetchMock = vi.fn<typeof fetch>();
beforeEach(() => {
  incoming.cookie = '__Host-sn_session=token';
  fetchMock.mockReset();
  vi.stubGlobal('fetch', fetchMock);
});
const refuse = (status: number, code: ErrorCode) =>
  Promise.reject(new ApiError(status, { code, message: 'No', field_errors: {}, request_id: 'r' }));

it('forwards the session and request id to the API', async () => {
  const call = vi.fn(async () => 'data');
  expect(await serverApi(call)).toBe('data');
  expect(call).toHaveBeenCalledWith({
    baseUrl: 'http://api:8000',
    headers: { cookie: incoming.cookie, 'x-request-id': 'r1' },
    cache: 'no-store',
  });
});

it('leads to sign-in when the session has ended, and only then', async () => {
  await expect(serverApi(() => refuse(401, 'UNAUTHENTICATED'))).rejects.toThrow(
    'redirect /sign-in',
  );
  await expect(serverApi(() => refuse(404, 'NOT_FOUND'))).rejects.toBeInstanceOf(ApiError);
});

it('believes a session only when the API does, so an old cookie cannot cause a loop', async () => {
  fetchMock.mockResolvedValueOnce(Response.json({ id: 'u' }));
  expect(await isSignedIn()).toBe(true);
  fetchMock.mockResolvedValueOnce(Response.json({}, { status: 401 }));
  expect(await isSignedIn()).toBe(false);

  fetchMock.mockClear();
  incoming.cookie = '';
  expect(await isSignedIn()).toBe(false);
  expect(fetchMock).not.toHaveBeenCalled();
});
