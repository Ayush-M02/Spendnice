import { Utensils } from 'lucide-react';

import { Logo } from '@/components/ui/Logo';
import { formatINR } from '@/lib/format';

// Made-up amounts in paise, for the picture only.
const SAMPLE = { balance: 90_311_00, spent: 28_700_00, saved: 15_000_00 };

/** What Spendnice is, beside the form on wide screens. */
export function SidePanel() {
  return (
    <div className="hidden flex-col gap-6 overflow-hidden bg-brand-weak px-12 py-11 min-[900px]:flex">
      <Logo />
      <p className="mt-7 max-w-[13ch] text-figure-xl">Money feels lighter here.</p>
      <p className="max-w-[40ch] text-section-title font-normal text-ink-2">
        See where your money goes, set a budget that fits, and get a friendly nudge before you
        overspend.
      </p>
      <div aria-hidden className="mt-auto grid max-w-110 gap-4">
        <div className="flex flex-col gap-3 rounded-lg bg-surface px-6 py-5 shadow-pop">
          <span className="text-ink-2">Available balance</span>
          <span className="text-figure">{formatINR(SAMPLE.balance)}</span>
          <span className="flex h-2 gap-1">
            <span className="w-[22%] rounded-pill bg-expense" />
            <span className="w-[12%] rounded-pill bg-transfer" />
            <span className="w-[66%] rounded-pill bg-income" />
          </span>
          <span className="flex flex-wrap gap-x-4 text-small text-ink-2">
            <span>
              <span className="mr-1.5 inline-block size-2 rounded-pill bg-expense" />
              Spent {formatINR(SAMPLE.spent)}
            </span>
            <span>
              <span className="mr-1.5 inline-block size-2 rounded-pill bg-transfer" />
              Saved {formatINR(SAMPLE.saved)}
            </span>
          </span>
        </div>
        <div className="flex items-center gap-4 rounded-lg bg-surface px-6 py-5 shadow-pop">
          <span className="grid size-11 shrink-0 place-items-center rounded-pill bg-cat-food text-on-brand">
            <Utensils className="size-5" />
          </span>
          <span>
            <span className="block text-body-strong">Food is at 70%</span>
            <span className="text-small text-ink-2">
              and your wallet is smiling from ear to ear.
            </span>
          </span>
        </div>
        <span className="text-label font-normal text-ink-2">Sample figures</span>
      </div>
    </div>
  );
}
