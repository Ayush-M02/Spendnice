import type { ReactNode } from 'react';

import { InfoTip } from './InfoTip';

interface KpiCardProps {
  label: string;
  /** The tooltip behind the info button. */
  explanation: ReactNode;
  /** Already formatted, such as `₹1,50,000`. */
  value: string;
  /** The hero number of the screen (`figure-xl`), or an ordinary KPI (`figure`). */
  hero?: boolean;
  /** `expense` shows the value in red, such as an amount over budget; `muted` greys a figure
   * that has nothing behind it yet. */
  tone?: 'expense' | 'muted';
  /** Under the value: a change, a bar, a legend. */
  children?: ReactNode;
}

const TONES = { expense: 'text-expense', muted: 'text-ink-3' } as const;

/** A labelled figure with its explanation. The parent gives it a card or a band to sit in. */
export function KpiCard({ label, explanation, value, hero = false, tone, children }: KpiCardProps) {
  return (
    <div className="flex min-w-0 flex-col gap-2 p-5">
      <div className="flex items-center gap-1 text-small font-medium text-ink-2">
        <h2>{label}</h2>
        <InfoTip label={`About ${label}`}>{explanation}</InfoTip>
      </div>
      <p
        className={`tabular-nums ${hero ? 'text-figure-xl' : 'text-figure'} ${tone ? TONES[tone] : ''} break-words`}
      >
        {value}
      </p>
      {children}
    </div>
  );
}
