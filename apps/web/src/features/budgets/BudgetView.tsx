import { BarChart3, Bell, CalendarClock, History, PiggyBank, Wallet } from 'lucide-react';
import type { Route } from 'next';

import type { AlertsOverview, BudgetOverview, BudgetVsActual, CategoryDetails } from '@/api';
import { PageHeader } from '@/components/layout/PageHeader';
import { Banner } from '@/components/ui/Banner';
import { ButtonLink } from '@/components/ui/Button';
import { Stepper } from '@/components/ui/Stepper';
import { BudgetAlerts, CrossedBanner } from '@/features/alerts';
import { formatDate, formatMonth } from '@/lib/format';
import type { BudgetAddress } from '@/lib/period';
import { budgetHref } from '@/lib/period';

import { AddressTabs } from './AddressTabs';
import { CategoryBudgets } from './CategoryBudgets';
import { CategoryComparison } from './CategoryComparison';
import { Legend } from './Legend';
import { MonthBars } from './MonthBars';
import { OverallBudgetForm } from './OverallBudgetForm';
import { OverallSummary } from './OverallSummary';

export const BUDGET_INTRO =
  'Plan what you want to spend, then compare it with what actually happened.';

interface BudgetViewProps {
  overview: BudgetOverview;
  alerts: AlertsOverview;
  vsActual: BudgetVsActual;
  /** The registry, for category names, icons and colours. */
  categories: readonly CategoryDetails[];
  /** The earliest start date the API takes. */
  earliestDate: string;
  /** Where the page is: its month as the address has it, and its tabs. */
  address: BudgetAddress;
}

/** The Budget page for one month: its budgets, their alerts and how they compare (PRODUCT_SPEC.md §6). */
export function BudgetView({
  overview,
  categories,
  alerts,
  vsActual,
  earliestDate,
  address,
}: BudgetViewProps) {
  const { tab } = address;
  // Amber in the table where an alert warns that a category is close to its limit.
  const nearIds = new Set(
    alerts.alerts_enabled
      ? alerts.alerts.flatMap(({ category_id: id, state, is_over: isOver }) =>
          id !== null && (state === 'near' || (state === 'repeat' && !isOver)) ? [id] : [],
        )
      : [],
  );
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
            earlierHref={
              month.earlier_month ? budgetHref({ ...address, month: month.earlier_month }) : null
            }
            laterHref={
              month.later_month ? budgetHref({ ...address, month: month.later_month }) : null
            }
          />
        }
      >
        {BUDGET_INTRO}
      </PageHeader>
      <CrossedBanner
        overview={alerts}
        categories={categories}
        alertsHref={`${budgetHref({ ...address, view: 'alerts' })}#alerts` as Route}
      />
      <section aria-label="Budgets" className="rounded-lg bg-surface p-5 shadow-card">
        <AddressTabs
          address={address}
          field="tab"
          label="Budget type"
          tabs={[
            {
              value: 'overall',
              label: 'Overall',
              icon: <Wallet aria-hidden className="size-4" />,
              content: (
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
                      <PastMonthNote month={month.month} address={address} />
                    )}
                  </div>
                  <div className="min-w-0 xl:col-span-7">
                    <OverallSummary overview={overview} isCurrent={isCurrent} />
                  </div>
                </div>
              ),
            },
            {
              value: 'category',
              label: 'Category-wise',
              icon: <PiggyBank aria-hidden className="size-4" />,
              content: (
                <div className="flex flex-col gap-4">
                  {!isCurrent && <PastMonthNote month={month.month} address={address} />}
                  <CategoryBudgets
                    overview={overview}
                    categories={categories}
                    isCurrent={isCurrent}
                    nearIds={nearIds}
                  />
                </div>
              ),
            },
          ]}
        />
      </section>
      <section
        id="alerts"
        aria-label="Alerts and comparison"
        className="scroll-mt-20 rounded-lg bg-surface p-5 shadow-card"
      >
        <AddressTabs
          address={address}
          field="view"
          label="Alerts and comparison"
          tabs={[
            {
              value: 'alerts',
              label: 'Budget alerts',
              icon: <Bell aria-hidden className="size-4" />,
              content: <BudgetAlerts overview={alerts} categories={categories} />,
            },
            {
              value: 'actual',
              label: 'Budget vs actual',
              icon: <BarChart3 aria-hidden className="size-4" />,
              content: (
                <div className="flex flex-col gap-4 pt-4">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <h2 className="text-section-title">
                      {tab === 'overall'
                        ? 'Budget vs actual by month'
                        : `Budget vs actual by category · ${formatMonth(month.month)}`}
                    </h2>
                    <Legend />
                  </div>
                  {tab === 'overall' ? (
                    <MonthBars months={vsActual.months} selected={month.month} />
                  ) : (
                    <CategoryComparison rows={vsActual.categories} categories={categories} />
                  )}
                </div>
              ),
            },
          ]}
        />
      </section>
    </div>
  );
}

function PastMonthNote({ month, address }: { month: string; address: BudgetAddress }) {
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
      <ButtonLink href={budgetHref({ ...address, month: undefined })} variant="secondary">
        <CalendarClock aria-hidden className="size-4" />
        Go to this month
      </ButtonLink>
    </div>
  );
}
