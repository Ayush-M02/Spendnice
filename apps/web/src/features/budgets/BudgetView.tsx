import { CalendarClock, History } from 'lucide-react';

import type { BudgetOverview, CategoryDetails } from '@/api';
import { PageHeader } from '@/components/layout/PageHeader';
import { Banner } from '@/components/ui/Banner';
import { ButtonLink } from '@/components/ui/Button';
import { Stepper } from '@/components/ui/Stepper';
import { formatDate, formatMonth } from '@/lib/format';
import type { BudgetTab } from '@/lib/period';
import { budgetHref } from '@/lib/period';

import { BudgetTabs } from './BudgetTabs';
import { CategoryBudgets } from './CategoryBudgets';

import { OverallBudgetForm } from './OverallBudgetForm';
import { OverallSummary } from './OverallSummary';

export const BUDGET_INTRO =
  'Plan what you want to spend, then compare it with what actually happened.';

interface BudgetViewProps {
  overview: BudgetOverview;
  /** The registry, for category names, icons and colours. */
  categories: readonly CategoryDetails[];
  /** The earliest start date the API takes. */
  earliestDate: string;
  tab: BudgetTab;
  /** The month as the address has it, if it has one. */
  addressMonth?: string | undefined;
}

/** The Budget page for one month: its stepper, and the overall budget (PRODUCT_SPEC.md §6). */
export function BudgetView({
  overview,
  categories,
  earliestDate,
  tab,
  addressMonth,
}: BudgetViewProps) {
  const { month, settings } = overview;
  // The API offers no later month than the current one.
  const isCurrent = month.later_month === null;
  const startDate = settings.overall_start_date;
  // A budget saved with a start date in a later month, planned ahead.
  const planned =
    isCurrent && startDate !== null && startDate.slice(0, 7) > month.month.slice(0, 7)
      ? startDate
      : null;
  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title="Budget"
        action={
          <Stepper
            label={formatMonth(month.month)}
            unit="month"
            earlierHref={month.earlier_month ? budgetHref(month.earlier_month, tab) : null}
            laterHref={month.later_month ? budgetHref(month.later_month, tab) : null}
          />
        }
      >
        {BUDGET_INTRO}
      </PageHeader>
      <section aria-label="Budgets" className="rounded-lg bg-surface p-5 shadow-card">
        <BudgetTabs
          tab={tab}
          month={addressMonth}
          overall={
            <div className="grid items-start gap-6 xl:grid-cols-12">
              <div className="flex flex-col gap-4 xl:col-span-5">
                {isCurrent ? (
                  <>
                    {planned && (
                      <Banner variant="info">
                        {overview.overall
                          ? `Your new budget starts on ${formatDate(planned)}. Until then, the earlier one applies.`
                          : `Your budget starts on ${formatDate(planned)}. This month has none.`}
                      </Banner>
                    )}
                    <OverallBudgetForm
                      settings={settings}
                      firstDay={month.month}
                      earliestDate={earliestDate}
                    />
                  </>
                ) : (
                  <PastMonthNote month={month.month} tab={tab} />
                )}
              </div>
              <div className="min-w-0 xl:col-span-7">
                <OverallSummary overview={overview} isCurrent={isCurrent} />
              </div>
            </div>
          }
          category={
            <div className="flex flex-col gap-4">
              {!isCurrent && <PastMonthNote month={month.month} tab={tab} />}
              <CategoryBudgets overview={overview} categories={categories} isCurrent={isCurrent} />
            </div>
          }
        />
      </section>
    </div>
  );
}

function PastMonthNote({ month, tab }: { month: string; tab: BudgetTab }) {
  return (
    <div className="flex flex-col items-start gap-3">
      <h2 className="flex items-center gap-2 text-section-title">
        <History aria-hidden className="size-5 text-ink-2" />
        {formatMonth(month)} is view-only
      </h2>
      <p className="text-ink-2">
        A budget applies from the month it is saved in, so earlier months keep the budgets they had.
        Set or change your budget in this month.
      </p>
      <ButtonLink href={budgetHref(undefined, tab)} variant="secondary">
        <CalendarClock aria-hidden className="size-4" />
        Go to this month
      </ButtonLink>
    </div>
  );
}
