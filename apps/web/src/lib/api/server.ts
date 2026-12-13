import 'server-only';

import { headers } from 'next/headers';

import { loadEnv } from '@/lib/env';

import type { ApiRequestOptions } from './fetcher';

const FORWARDED_HEADERS = ['cookie', 'x-request-id'];

/**
 * Call the API from a server component as the signed-in user:
 * `const config = await serverApi(systemConfig)`.
 */
export async function serverApi<T>(call: (options: ApiRequestOptions) => Promise<T>): Promise<T> {
  const incoming = await headers();
  // A plain object, because the generated client spreads it.
  const forwarded: Record<string, string> = {};
  for (const name of FORWARDED_HEADERS) {
    const value = incoming.get(name);
    if (value !== null) forwarded[name] = value;
  }
  return call({ baseUrl: loadEnv().API_INTERNAL_URL, headers: forwarded, cache: 'no-store' });
}
