import type { AlertDetails, CategoryDetails } from '@/api';
import { Chip } from '@/components/ui/Chip';

import { alertFacts, alertName, alertText, STATE_LABELS, STATE_TONES, stateIcon } from './labels';

const ICON_TONES = {
  income: 'bg-income-weak text-income',
  warning: 'bg-warning-weak text-warning',
  expense: 'bg-expense-weak text-expense',
} as const;

interface AlertCardProps {
  alert: AlertDetails;
  categories: readonly CategoryDetails[];
  humour: boolean;
}

/** One budget's alert: its state, its comment and the figures behind it (§6.3). */
export function AlertCard({ alert, categories, humour }: AlertCardProps) {
  const tone = STATE_TONES[alert.state];
  const name = alertName(alert, categories);
  return (
    <li className="flex gap-3 rounded-md border border-line p-4">
      <span className={`grid size-9 shrink-0 place-items-center rounded-pill ${ICON_TONES[tone]}`}>
        {stateIcon(alert.state)}
      </span>
      <div className="flex min-w-0 flex-col gap-1.5">
        <div className="flex flex-wrap items-center gap-2">
          <h3 className="text-body-strong">{name}</h3>
          <Chip variant={tone}>{STATE_LABELS[alert.state]}</Chip>
        </div>
        <p>{alertText(alert, humour)}</p>
        <p className="text-small text-ink-2 tabular-nums">{alertFacts(alert)}</p>
      </div>
    </li>
  );
}
