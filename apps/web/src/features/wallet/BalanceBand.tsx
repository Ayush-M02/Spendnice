import type { WalletSummary } from '@/api';
import { KpiCard } from '@/components/ui/KpiCard';
import { formatDate, formatINR } from '@/lib/format';

import { ChangeChip } from './ChangeChip';
import { comparedWith } from './labels';
import { SpendSplitBar } from './SpendSplitBar';

interface BalanceBandProps {
  summary: WalletSummary;
}

/** Available balance with its split, then Starting amount and Total expenses (§4.2). */
export function BalanceBand({ summary }: BalanceBandProps) {
  const { kpis, period, comparison } = summary;
  const from = formatDate(period.date_from);
  // Greyed until there is a first transaction.
  const tone = summary.first_transaction_date === null ? { tone: 'muted' as const } : {};
  return (
    <section
      aria-label="Balance"
      className="grid divide-line rounded-lg bg-surface shadow-card max-lg:divide-y lg:grid-cols-[1.4fr_1fr_1fr] lg:divide-x"
    >
      <KpiCard
        hero
        label="Available balance"
        value={formatINR(kpis.available_balance_paise)}
        {...tone}
        explanation={
          `Starting amount ${formatINR(kpis.starting_amount_paise)}` +
          ` + income ${formatINR(kpis.income_paise)}` +
          ` − expenses ${formatINR(kpis.total_expenses_paise)}` +
          ` − moved to savings and investments ${formatINR(kpis.saved_paise)}.`
        }
      >
        <SpendSplitBar split={kpis.spend_split} />
      </KpiCard>
      <KpiCard
        label="Starting amount"
        value={formatINR(kpis.starting_amount_paise)}
        {...tone}
        explanation={`Money across your bank accounts and cash on ${from}, before this period's transactions. Emergency fund and investments are tracked separately.`}
      >
        {comparison ? (
          <ChangeChip
            tenths={comparison.starting_amount_change_tenths}
            upIsGood
            against={`vs ${formatDate(comparison.date_from)}`}
          />
        ) : (
          <NoEarlierData />
        )}
      </KpiCard>
      <KpiCard
        label="Total expenses"
        value={formatINR(kpis.total_expenses_paise)}
        {...tone}
        explanation={`Everything you spent from ${from} to ${formatDate(period.date_to)}. Transfers between your own accounts and card bill payments are not counted.`}
      >
        {comparison ? (
          <ChangeChip
            tenths={comparison.total_expenses_change_tenths}
            upIsGood={false}
            against={`vs ${comparedWith(period, comparison)}`}
          />
        ) : (
          <NoEarlierData />
        )}
      </KpiCard>
    </section>
  );
}

function NoEarlierData() {
  return <p className="text-small text-ink-2">No earlier data</p>;
}
