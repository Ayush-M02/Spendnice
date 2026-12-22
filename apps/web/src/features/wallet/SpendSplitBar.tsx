import type { SpendSplitDetails } from '@/api';
import { formatINR } from '@/lib/format';

const PARTS = [
  { key: 'spent_paise', label: 'Spent', fill: 'fill-expense', dot: 'bg-expense' },
  { key: 'saved_paise', label: 'Saved', fill: 'fill-transfer', dot: 'bg-transfer' },
  { key: 'available_paise', label: 'Available', fill: 'fill-income', dot: 'bg-income' },
] as const;

interface SpendSplitBarProps {
  split: SpendSplitDetails;
}

/**
 * Where the period's money went, as one bar and the same figures as text. The bar is drawn in
 * paise on a stretched SVG, so nothing is divided and no inline style is needed.
 */
export function SpendSplitBar({ split }: SpendSplitBarProps) {
  // Where each part starts on the bar: drawing positions, not figures anyone reads.
  const parts = PARTS.map((part, index) => ({
    ...part,
    amount: split[part.key],
    start: PARTS.slice(0, index).reduce((sum, earlier) => sum + split[earlier.key], 0),
  }));
  const total = parts.reduce((sum, part) => sum + part.amount, 0);
  const summary = parts.map((part) => `${part.label} ${formatINR(part.amount)}`).join(', ');
  return (
    <div className="flex flex-col gap-2">
      <svg
        role="img"
        aria-label={`Where this period's money went: ${summary}`}
        viewBox={`0 0 ${Math.max(total, 1)} 1`}
        preserveAspectRatio="none"
        className="h-2.5 w-full overflow-hidden rounded-pill bg-hover"
      >
        {parts.map(
          (part) =>
            part.amount > 0 && (
              <rect
                key={part.key}
                x={part.start}
                y={0}
                width={part.amount}
                height={1}
                className={`${part.fill} stroke-surface`}
                strokeWidth={2}
                vectorEffect="non-scaling-stroke"
              />
            ),
        )}
      </svg>
      <ul className="flex flex-wrap gap-x-4 gap-y-1 text-small text-ink-2">
        {parts.map((part) => (
          <li key={part.key} className="inline-flex items-center gap-1.5">
            <span aria-hidden className={`size-2.5 rounded-pill ${part.dot}`} />
            {part.label} <span className="tabular-nums">{formatINR(part.amount)}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
