import { CircleCheck, Target, TriangleAlert } from 'lucide-react';
import type { ReactNode } from 'react';

import type { AlertDetails, AlertState, CategoryDetails } from '@/api';
import { formatINR } from '@/lib/format';

export const STATE_LABELS: Record<AlertState, string> = {
  ok: 'On track',
  pace: 'Ahead of pace',
  near: 'Approaching limit',
  over: 'Budget crossed',
  repeat: 'Repeatedly over',
};

/** The chip's colour: green on track, amber for a warning, red once over or repeatedly over. */
export const STATE_TONES: Record<AlertState, 'income' | 'warning' | 'expense'> = {
  ok: 'income',
  pace: 'warning',
  near: 'warning',
  over: 'expense',
  repeat: 'expense',
};

export function stateIcon(state: AlertState, className = 'size-4'): ReactNode {
  if (state === 'ok') return <CircleCheck aria-hidden className={className} />;
  if (state === 'pace') return <Target aria-hidden className={className} />;
  return <TriangleAlert aria-hidden className={className} />;
}

/** "Overall budget", or the category's name. */
export function alertName(
  alert: Pick<AlertDetails, 'category_id'>,
  categories: readonly CategoryDetails[] | undefined,
): string {
  if (alert.category_id === null) return 'Overall budget';
  return categories?.find(({ id }) => id === alert.category_id)?.name ?? alert.category_id;
}

/** "₹5,600 of ₹5,000 · 112% · ₹600 over · over in 2 of the last 3 months" ("over last month" after one). */
export function alertFacts(alert: AlertDetails): string {
  const parts = [
    `${formatINR(alert.spent_paise)} of ${formatINR(alert.budget_paise)}`,
    `${alert.used_percent}%`,
    alert.is_over ? `${formatINR(-alert.left_paise)} over` : `${formatINR(alert.left_paise)} left`,
  ];
  if (alert.months_over > 0 && alert.months_compared === 1) {
    parts.push('over last month');
  } else if (alert.months_over > 0) {
    parts.push(`over in ${alert.months_over} of the last ${alert.months_compared} months`);
  }
  return parts.join(' · ');
}

/** The alert's comment in the tone the person chose. */
export const alertText = (alert: AlertDetails, humour: boolean) =>
  humour ? alert.humorous : alert.serious;
