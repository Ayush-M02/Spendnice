'use client';

import { BarChart3, Bell, PiggyBank, Wallet } from 'lucide-react';
import { useRouter } from 'next/navigation';
import type { ReactNode } from 'react';

import { Tabs } from '@/components/ui/Tabs';
import type { BudgetAddress, BudgetSection, BudgetTab } from '@/lib/period';
import { budgetHref } from '@/lib/period';
import { useSavedValue } from '@/lib/useSavedValue';

import { Legend } from './Legend';

interface BudgetSectionsProps {
  address: BudgetAddress;
  /** The month on show, written out: "December 2026". */
  monthName: string;
  overall: ReactNode;
  category: ReactNode;
  alerts: ReactNode;
  /** Budget vs actual for each tab above: by month, and by category. */
  byMonth: ReactNode;
  byCategory: ReactNode;
}

/**
 * The page's two cards, each with tabs: Overall and Category-wise, then Budget alerts and
 * Budget vs actual. Both choices live in the address, so stepping months keeps them. A tab
 * shows at once and the address follows; one place holds both, so quick taps on the two
 * rows never undo each other.
 */
export function BudgetSections({
  address,
  monthName,
  overall,
  category,
  alerts,
  byMonth,
  byCategory,
}: BudgetSectionsProps) {
  const router = useRouter();
  // The address can change them too, such as the sidebar's link to Budget.
  const [tab, setTab] = useSavedValue(address.tab);
  const [view, setView] = useSavedValue(address.view);
  const go = (next: { tab: BudgetTab; view: BudgetSection }) =>
    router.replace(budgetHref({ month: address.month, ...next }), { scroll: false });

  return (
    <>
      <section aria-label="Budgets" className="rounded-lg bg-surface p-5 shadow-card">
        <Tabs
          label="Budget type"
          value={tab}
          onChange={(next) => {
            setTab(next);
            go({ tab: next, view });
          }}
          tabs={[
            {
              value: 'overall',
              label: 'Overall',
              icon: <Wallet aria-hidden className="size-4" />,
              content: overall,
            },
            {
              value: 'category',
              label: 'Category-wise',
              icon: <PiggyBank aria-hidden className="size-4" />,
              content: category,
            },
          ]}
        />
      </section>
      <section
        id="alerts"
        aria-label="Alerts and comparison"
        className="scroll-mt-20 rounded-lg bg-surface p-5 shadow-card"
      >
        <Tabs
          label="Alerts and comparison"
          value={view}
          onChange={(next) => {
            setView(next);
            go({ tab, view: next });
          }}
          tabs={[
            {
              value: 'alerts',
              label: 'Budget alerts',
              icon: <Bell aria-hidden className="size-4" />,
              content: alerts,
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
                        : `Budget vs actual by category · ${monthName}`}
                    </h2>
                    <Legend />
                  </div>
                  {tab === 'overall' ? byMonth : byCategory}
                </div>
              ),
            },
          ]}
        />
      </section>
    </>
  );
}
