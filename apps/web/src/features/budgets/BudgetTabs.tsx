'use client';

import { PiggyBank, Wallet } from 'lucide-react';
import { useRouter } from 'next/navigation';
import type { ReactNode } from 'react';
import { useState } from 'react';

import { Tabs } from '@/components/ui/Tabs';
import type { BudgetTab } from '@/lib/period';
import { budgetHref } from '@/lib/period';

interface BudgetTabsProps {
  tab: BudgetTab;
  /** The month in the address, so switching tabs keeps it. None for the current month. */
  month: string | undefined;
  overall: ReactNode;
  category: ReactNode;
}

/** Overall and Category-wise. The tab lives in the address, so stepping months keeps it. */
export function BudgetTabs({ tab, month, overall, category }: BudgetTabsProps) {
  const router = useRouter();
  const [shown, setShown] = useState(tab);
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
