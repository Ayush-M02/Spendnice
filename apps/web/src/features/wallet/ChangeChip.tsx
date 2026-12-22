import { ArrowDown, ArrowUp } from 'lucide-react';

import { Chip } from '@/components/ui/Chip';
import { formatTenths } from '@/lib/format';

/** Changes under half a percent are shown without praise or blame. */
const FLAT_TENTHS = 5;

interface ChangeChipProps {
  /** Tenths of a percent from the API, or null when the earlier figure was zero. */
  tenths: number | null;
  /** Up is good for a balance, bad for spending. */
  upIsGood: boolean;
  /** "vs 01 Nov – 21 Nov 2026". */
  against: string;
}

/** A change since the earlier period: an arrow and a word say which way, not colour alone. */
export function ChangeChip({ tenths, upIsGood, against }: ChangeChipProps) {
  if (tenths === null) {
    return <p className="text-small text-ink-2">{against}: no data</p>;
  }
  if (tenths === 0) {
    return (
      <p className="flex flex-wrap items-center gap-2 text-small text-ink-2">
        <Chip variant="neutral">No change</Chip>
        {against}
      </p>
    );
  }
  const isUp = tenths > 0;
  const Arrow = isUp ? ArrowUp : ArrowDown;
  const variant =
    Math.abs(tenths) < FLAT_TENTHS ? 'neutral' : isUp === upIsGood ? 'income' : 'expense';
  return (
    <p className="flex flex-wrap items-center gap-2 text-small text-ink-2">
      <Chip variant={variant} icon={<Arrow aria-hidden className="size-3.5" />}>
        <span className="sr-only">{isUp ? 'Up' : 'Down'}</span>
        {formatTenths(Math.abs(tenths))}
      </Chip>
      {against}
    </p>
  );
}
