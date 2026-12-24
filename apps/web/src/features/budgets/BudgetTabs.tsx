'use client';

import { PiggyBank, Wallet } from 'lucide-react';
import { useRouter } from 'next/navigation';
import type { ReactNode } from 'react';

import { Tabs } from '@/components/ui/Tabs';
import type { BudgetTab } from '@/lib/period';
import { budgetHref } from '@/lib/period';
import { useSavedValue } from '@/lib/useSavedValue';

interface BudgetTabsProps {
  tab: BudgetTab;
  /** The month exactly as the address has it (`2026-12`), or none: switching tabs keeps it. */
  month: string | undefined;
  overall: ReactNode;
  category: ReactNode;
}

/** Overall and Category-wise. The tab lives in the address, so stepping months keeps it. */
export function BudgetTabs({ tab, month, overall, category }: BudgetTabsProps) {
  const router = useRouter();
  // The address can change the tab too, such as the sidebar's link to Budget.
  const [shown, setShown] = useSavedValue(tab);
  return (
    <Tabs
      label="Budget type"
      value={shown}
      onChange={(next) => {
        setShown(next);
        router.replace(budgetHref(month, next), { scroll: false });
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
  );
}
