/** The Wallet View's period as it lives in the URL (`?mode=month&m=2026-12`). */

import type { Route } from 'next';

import type { PeriodMode, WalletSummaryParams } from '@/api';

export type SearchParams = Record<string, string | string[] | undefined>;

const PERIOD_KEYS = ['mode', 'm', 'from', 'to'] as const;

/**
 * The API parameters in a page's search params: only those it knows, and only when they hold
 * something. The API decides whether they are allowed.
 */
export function periodParams(search: SearchParams): WalletSummaryParams {
  const params: Record<string, string> = {};
  for (const key of PERIOD_KEYS) {
    const raw = search[key];
    const value = Array.isArray(raw) ? raw[0] : raw;
    // Left out when empty: the generated client would send null as the text "null".
    if (value) params[key] = value;
  }
  return params as WalletSummaryParams;
}

/** The address of a period. No parameters is the current month. */
export function periodHref(params: WalletSummaryParams): Route {
  const query = new URLSearchParams();
  for (const key of PERIOD_KEYS) {
    const value = params[key];
    if (value) query.set(key, value);
  }
  const text = query.toString();
  return (text ? `/wallet?${text}` : '/wallet') as Route;
}

/** Where an arrow goes: the month or week starting on `firstDay`, which the API gives. */
export function stepHref(mode: Exclude<PeriodMode, 'custom'>, firstDay: string): Route {
  return mode === 'month'
    ? periodHref({ mode, m: firstDay.slice(0, 'YYYY-MM'.length) })
    : periodHref({ mode, from: firstDay });
}
