/**
 * Periods as they live in the URL: the Wallet View's (`?mode=month&m=2026-12`) and the Budget
 * page's month (`?month=2026-12`).
 */

import type { Route } from 'next';

import type { BudgetsGetParams, PeriodDetails, PeriodMode, WalletSummaryParams } from '@/api';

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

/**
 * The parameters that name exactly the period the API resolved, so later requests ask for the
 * same days even after midnight turns "this month" into the next.
 */
export function paramsOf(period: PeriodDetails): WalletSummaryParams {
  if (period.mode === 'month') return { mode: 'month', m: period.date_from.slice(0, 7) };
  if (period.mode === 'week') return { mode: 'week', from: period.date_from };
  return { mode: 'custom', from: period.date_from, to: period.date_to };
}

/** The Budget page's month in its search params, if one was given. The API checks it. */
export function budgetParams(search: SearchParams): BudgetsGetParams {
  const raw = search.month;
  const month = Array.isArray(raw) ? raw[0] : raw;
  return month ? { month } : {};
}

/** The Budget page's tabs. Overall is the default and is left out of the address. */
export type BudgetTab = 'overall' | 'category';

/** The tab in the Budget page's search params. Anything else is Overall. */
export function budgetTab(search: SearchParams): BudgetTab {
  const raw = search.tab;
  return (Array.isArray(raw) ? raw[0] : raw) === 'category' ? 'category' : 'overall';
}

/** The Budget page for the month starting on `firstDay` (the current month without one). */
export function budgetHref(firstDay?: string, tab: BudgetTab = 'overall'): Route {
  const query = new URLSearchParams();
  if (tab !== 'overall') query.set('tab', tab);
  if (firstDay) query.set('month', firstDay.slice(0, 'YYYY-MM'.length));
  const text = query.toString();
  return (text ? `/budget?${text}` : '/budget') as Route;
}
