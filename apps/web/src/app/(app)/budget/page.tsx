import type { Metadata } from 'next';
import { Suspense } from 'react';

import type { BudgetsGetParams } from '@/api';
import { budgetsGet, systemConfig } from '@/api';
import { BudgetSkeleton, BudgetView } from '@/features/budgets';
import { loadOrLeave, serverApi } from '@/lib/api/server';
import { budgetParams } from '@/lib/period';

export const metadata: Metadata = { title: 'Budget' };

export default async function BudgetPage({ searchParams }: PageProps<'/budget'>) {
  const params = budgetParams(await searchParams);
  // Keyed by the month, so another month shows skeletons. A refresh after a save keeps the
  // key, so the figures update in place.
  return (
    <Suspense key={params.month ?? 'current'} fallback={<BudgetSkeleton />}>
      <Budget params={params} />
    </Suspense>
  );
}

async function Budget({ params }: { params: BudgetsGetParams }) {
  const [overview, config] = await Promise.all([
    loadOrLeave(() => serverApi((options) => budgetsGet(params, options)), {
      hasParams: params.month !== undefined,
      fallback: '/budget',
    }),
    serverApi(systemConfig),
  ]);
  return <BudgetView overview={overview} earliestDate={config.earliest_transaction_date} />;
}
