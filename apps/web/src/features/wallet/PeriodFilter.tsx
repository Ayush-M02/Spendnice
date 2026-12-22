'use client';

import { ChevronLeft, ChevronRight } from 'lucide-react';
import { useRouter } from 'next/navigation';
import type { FormEvent } from 'react';
import { useState } from 'react';

import type { PeriodDetails, PeriodMode } from '@/api';
import { FieldMessage } from '@/api';
import { Button, ButtonLink } from '@/components/ui/Button';
import { Segmented } from '@/components/ui/Segmented';
import { periodHref, stepHref } from '@/lib/period';

import { stepperLabel } from './labels';

const MODES: readonly { value: PeriodMode; label: string }[] = [
  { value: 'month', label: 'Monthly' },
  { value: 'week', label: 'Weekly' },
  { value: 'custom', label: 'Custom' },
];

interface PeriodFilterProps {
  period: PeriodDetails;
  /** The limits for a custom period's dates. */
  today: string;
  firstTransactionDate: string;
}

/** Monthly, Weekly or Custom (§4.1). The period lives in the URL. */
export function PeriodFilter({ period, today, firstTransactionDate }: PeriodFilterProps) {
  const router = useRouter();
  const [isCustom, setIsCustom] = useState(period.mode === 'custom');
  const choose = (mode: PeriodMode) => {
    if (mode === 'custom') {
      setIsCustom(true);
      return;
    }
    setIsCustom(false);
    // No date: the current month or week.
    router.push(periodHref({ mode }), { scroll: false });
  };
  return (
    <div className="flex flex-wrap items-center gap-3">
      <Segmented
        label="Period"
        value={isCustom ? 'custom' : period.mode}
        options={MODES}
        onChange={choose}
      />
      {isCustom ? (
        <CustomRange period={period} min={firstTransactionDate} max={today} />
      ) : (
        <Stepper period={period} />
      )}
    </div>
  );
}

function Stepper({ period }: { period: PeriodDetails }) {
  if (period.mode === 'custom') return null;
  const unit = period.mode === 'month' ? 'month' : 'week';
  const arrow = (firstDay: string | null, label: string, icon: React.ReactNode) =>
    firstDay ? (
      <ButtonLink
        href={stepHref(period.mode as 'month' | 'week', firstDay)}
        scroll={false}
        variant="ghost"
        size="sm"
        aria-label={label}
        className="px-2"
      >
        {icon}
      </ButtonLink>
    ) : (
      <Button variant="ghost" size="sm" aria-label={label} disabled className="px-2">
        {icon}
      </Button>
    );
  return (
    <div className="inline-flex items-center gap-1 rounded-pill bg-surface p-1 shadow-card">
      {arrow(
        period.earlier_from,
        `Previous ${unit}`,
        <ChevronLeft aria-hidden className="size-5" />,
      )}
      <span className="min-w-36 text-center text-body-strong whitespace-nowrap">
        {stepperLabel(period)}
      </span>
      {arrow(period.later_from, `Next ${unit}`, <ChevronRight aria-hidden className="size-5" />)}
    </div>
  );
}

interface CustomRangeProps {
  period: PeriodDetails;
  min: string;
  max: string;
}

function CustomRange({ period, min, max }: CustomRangeProps) {
  const router = useRouter();
  // Starts from the period on show, kept within what may be chosen.
  const [from, setFrom] = useState(period.date_from < min ? min : period.date_from);
  const [to, setTo] = useState(period.date_to);
  const [error, setError] = useState('');
  const apply = (event: FormEvent) => {
    event.preventDefault();
    // The API checks again; these spare a trip for what the inputs can already tell.
    if (!from || !to) return setError(FieldMessage.DATE_MISSING);
    if (from > to) return setError(FieldMessage.DATE_RANGE_REVERSED);
    setError('');
    router.push(periodHref({ mode: 'custom', from, to }), { scroll: false });
  };
  const input =
    'min-h-11 rounded-pill border border-line-2 bg-surface px-3 text-body aria-invalid:border-expense';
  return (
    <form noValidate onSubmit={apply} className="flex flex-wrap items-end gap-2">
      <label className="flex flex-col gap-1 text-small font-medium text-ink-2">
        From
        <input
          type="date"
          value={from}
          min={min}
          max={max}
          aria-invalid={error !== '' || undefined}
          aria-describedby={error ? 'period-error' : undefined}
          onChange={(event) => setFrom(event.target.value)}
          className={input}
        />
      </label>
      <label className="flex flex-col gap-1 text-small font-medium text-ink-2">
        To
        <input
          type="date"
          value={to}
          min={min}
          max={max}
          onChange={(event) => setTo(event.target.value)}
          className={input}
        />
      </label>
      <Button type="submit" size="sm">
        Apply
      </Button>
      {error && (
        <p id="period-error" role="alert" className="w-full text-small text-expense">
          {error}
        </p>
      )}
    </form>
  );
}
