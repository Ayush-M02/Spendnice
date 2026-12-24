import type { BudgetOverview } from '@/api';
import { KpiCard } from '@/components/ui/KpiCard';
import { formatDate, formatINR, formatMonth } from '@/lib/format';

interface OverallSummaryProps {
  overview: BudgetOverview;
  /** The month on show is the current one, where a budget can still be set. */
  isCurrent: boolean;
}

/** Budget, Spent, and Left or Over for the month on show (PRODUCT_SPEC.md §6.1). */
export function OverallSummary({ overview, isCurrent }: OverallSummaryProps) {
  const { month, overall, spent_paise: spent } = overview;
  const name = formatMonth(month.month);
  const spentExplanation =
    `Everything you spent from ${formatDate(month.month)} to ${formatDate(month.date_to)}.` +
    ' Transfers between your own accounts, card bill payments and savings are not counted.';
  return (
    <section aria-labelledby="overall-summary-title" className="flex min-w-0 flex-col gap-3">
      <h2 id="overall-summary-title" className="text-section-title">
        {name} at a glance
      </h2>
      <div
        className={`grid divide-line rounded-lg border border-line max-sm:divide-y sm:divide-x ${overall ? 'sm:grid-cols-3' : 'sm:grid-cols-2'}`}
      >
        {overall ? (
          <KpiCard
            label="Budget"
            value={formatINR(overall.budget_paise)}
            explanation={`The overall budget ${name} had. A weekly budget counts once for every 7 days of the month.`}
          />
        ) : (
          <KpiCard
            label="Budget"
            value="None"
            explanation={
              isCurrent
                ? 'No overall budget for this month yet. Set one to see what is left.'
                : `${name} had no overall budget.`
            }
          />
        )}
        <KpiCard label="Spent" value={formatINR(spent)} explanation={spentExplanation} />
        {overall &&
          (overall.is_over ? (
            <KpiCard
              label="Over"
              tone="expense"
              value={formatINR(-overall.left_paise)}
              explanation={`Spent ${formatINR(overall.spent_paise)} against a budget of ${formatINR(overall.budget_paise)}.`}
            />
          ) : (
            <KpiCard
              label="Left"
              value={formatINR(overall.left_paise)}
              explanation={`Budget ${formatINR(overall.budget_paise)} minus spent ${formatINR(overall.spent_paise)}.`}
            />
          ))}
      </div>
    </section>
  );
}
