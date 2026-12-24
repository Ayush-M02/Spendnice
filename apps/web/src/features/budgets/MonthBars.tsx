'use client';

import { useState } from 'react';

import type { MonthVsActual } from '@/api';
import { formatINR, formatMonth, formatMonthAbbr } from '@/lib/format';

interface MonthBarsProps {
  /** Oldest first, as the API sends them. */
  months: readonly MonthVsActual[];
  /** The month on show on the page, highlighted. */
  selected: string;
}

/** One month's figures in words: a bar's name, and the line under the chart. */
function describe(month: MonthVsActual): string {
  const name = `${formatMonth(month.month)}${month.is_partial ? ' (to date)' : ''}`;
  const { overall } = month;
  if (!overall) return `${name}: no overall budget, spent ${formatINR(month.spent_paise)}`;
  const rest = overall.is_over
    ? `${formatINR(-overall.left_paise)} over`
    : `${formatINR(overall.left_paise)} left`;
  return `${name}: budget ${formatINR(overall.budget_paise)}, spent ${formatINR(overall.spent_paise)}, ${overall.used_percent}%, ${rest}`;
}

/**
 * Each month's overall budget beside what was spent (§6.3). A bar's figures show when it is
 * pointed at, tapped or reached with the keyboard.
 */
export function MonthBars({ months, selected }: MonthBarsProps) {
  const [pointed, setPointed] = useState(selected);
  const shown = months.find(({ month }) => month === pointed) ?? months.at(-1);
  // The bars share one scale, drawn by the browser from the tallest figure.
  const top = Math.max(
    1,
    ...months.map(({ overall, spent_paise }) => Math.max(overall?.budget_paise ?? 0, spent_paise)),
  );
  return (
    <div className="flex flex-col gap-3">
      <div
        role="group"
        aria-label="Budget and spending by month"
        className="flex h-52 items-stretch gap-1 border-b border-line"
      >
        {months.map((month) => {
          const budget = month.overall?.budget_paise ?? 0;
          const isOver = month.overall?.is_over ?? false;
          const isSelected = month.month === selected;
          return (
            <button
              key={month.month}
              type="button"
              aria-label={describe(month)}
              aria-current={isSelected ? 'date' : undefined}
              onPointerEnter={() => setPointed(month.month)}
              onFocus={() => setPointed(month.month)}
              onClick={() => setPointed(month.month)}
              className={`flex min-w-0 flex-1 flex-col items-center gap-2 rounded-t-sm pt-2 hover:bg-hover ${isSelected ? 'bg-hover' : ''}`}
            >
              <span className="relative w-full max-w-14 flex-1">
                <svg
                  aria-hidden
                  viewBox={`0 0 2.2 ${top}`}
                  preserveAspectRatio="none"
                  className="absolute inset-0 size-full"
                >
                  {budget > 0 && (
                    <rect
                      x={0}
                      y={top - budget}
                      width={1}
                      height={budget}
                      vectorEffect="non-scaling-stroke"
                      className="fill-plan stroke-line-2"
                    />
                  )}
                  {month.spent_paise > 0 && (
                    <rect
                      x={1.2}
                      y={top - month.spent_paise}
                      width={1}
                      height={month.spent_paise}
                      className={isOver ? 'fill-expense' : 'fill-brand'}
                    />
                  )}
                </svg>
              </span>
              <span
                className={`pb-1 text-small ${isSelected ? 'font-semibold text-ink' : 'text-ink-2'}`}
              >
                {formatMonthAbbr(month.month)}
                {month.is_partial && <span aria-hidden>*</span>}
              </span>
            </button>
          );
        })}
      </div>
      {shown && (
        // Not live: each bar's name already says the same.
        <p className="text-small text-ink-2 tabular-nums">{describe(shown)}</p>
      )}
      {months.some(({ is_partial }) => is_partial) && (
        <p className="text-small text-ink-3">* This month so far.</p>
      )}
    </div>
  );
}
