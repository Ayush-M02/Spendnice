import 'server-only';

import type { Route } from 'next';
import { cookies, headers } from 'next/headers';
import { redirect } from 'next/navigation';
import { cache } from 'react';

import { authMe } from '@/api';
import { loadEnv } from '@/lib/env';
import { SESSION_COOKIE } from '@/lib/session';

import { ApiError } from './errors';
import type { ApiRequestOptions } from './fetcher';

const FORWARDED_HEADERS = ['cookie', 'x-request-id'];

type ApiCall<T> = (options: ApiRequestOptions) => Promise<T>;

/**
 * Call the API from a server component as the signed-in user:
 * `const config = await serverApi(systemConfig)`. Without a session it leads to /sign-in.
 */
export async function serverApi<T>(call: ApiCall<T>): Promise<T> {
  return callWithCookies(call).catch((error: unknown) => {
    if (error instanceof ApiError && error.code === 'UNAUTHENTICATED') redirect('/sign-in');
    throw error;
  });
}

/**
 * Load a page's data for the period in its URL. A period the API refuses, such as an old or
 * hand-edited link, leads to `fallback`, the page without one.
 */
export async function loadOrLeave<T>(
  load: () => Promise<T>,
  { hasParams, fallback }: { hasParams: boolean; fallback: Route },
): Promise<T> {
  try {
    return await load();
  } catch (error) {
    const refused = error instanceof ApiError && error.code === 'VALIDATION_FAILED';
    if (!refused || !hasParams) throw error;
  }
  redirect(fallback);
}

/** The signed-in user. The layout and its page share one call per request. */
export const currentUser = cache(() => serverApi(authMe));

/** Whether the visitor has a working session, for pages that also work without one. */
export async function isSignedIn(): Promise<boolean> {
  if (!(await cookies()).has(SESSION_COOKIE)) return false;
  return callWithCookies(authMe).then(
    () => true,
    () => false,
  );
}

async function callWithCookies<T>(call: ApiCall<T>): Promise<T> {
  const incoming = await headers();
  // A plain object, because the generated client spreads it.
  const forwarded: Record<string, string> = {};
  for (const name of FORWARDED_HEADERS) {
    const value = incoming.get(name);
    if (value !== null) forwarded[name] = value;
  }
  return call({ baseUrl: loadEnv().API_INTERNAL_URL, headers: forwarded, cache: 'no-store' });
}
