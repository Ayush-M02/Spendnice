/** Words for a period, built from the dates the API sends. */

import type { ComparisonDetails, PeriodDetails } from '@/api';
import { formatDate, formatDateShort, formatMonth, formatRange } from '@/lib/format';

/** "December 2026", "Week of 07 Dec 2026" or "Custom range". */
export function periodLabel(period: PeriodDetails): string {
  if (period.mode === 'month') return formatMonth(period.date_from);
  if (period.mode === 'week') return `Week of ${formatDate(period.date_from)}`;
  return 'Custom range';
}

/** What the arrows sit around: "December 2026" or "Week of 07 Dec". */
export function stepperLabel(period: PeriodDetails): string {
  return period.mode === 'week'
    ? `Week of ${formatDateShort(period.date_from)}`
    : formatMonth(period.date_from);
}

/** "01 Dec – 21 Dec 2026, month to date". */
export function periodDays(period: PeriodDetails): string {
  const days = formatRange(period.date_from, period.date_to);
  if (!period.is_partial) return days;
  return `${days}, ${period.mode === 'week' ? 'week' : 'month'} to date`;
}

/** The earlier days a change is measured against: "November 2026" or a range. */
export function comparedWith(period: PeriodDetails, comparison: ComparisonDetails): string {
  return period.mode === 'month' && !period.is_partial
    ? formatMonth(comparison.date_from)
    : formatRange(comparison.date_from, comparison.date_to);
}
