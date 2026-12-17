import { PiggyBank } from 'lucide-react';
import type { Metadata } from 'next';

import { PageHeader } from '@/components/layout/PageHeader';
import { EmptyState } from '@/components/ui/EmptyState';

export const metadata: Metadata = { title: 'Budget' };

/** M4 adds its content. */
export default function BudgetPage() {
  return (
    <>
      <PageHeader title="Budget">
        Plan what you want to spend, then compare it with what actually happened.
      </PageHeader>
      <EmptyState icon={<PiggyBank aria-hidden className="size-7" />} title="No budgets yet">
        Your monthly budget and its alerts will show here. Setting budgets is coming soon.
      </EmptyState>
    </>
  );
}
