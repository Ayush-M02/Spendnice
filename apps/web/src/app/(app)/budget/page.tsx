import type { Metadata } from 'next';
import { Suspense } from 'react';

import type { BudgetsGetParams } from '@/api';
import { budgetsGet, categoriesList, systemConfig } from '@/api';
import { BudgetSkeleton, BudgetView } from '@/features/budgets';
import { loadOrLeave, serverApi } from '@/lib/api/server';
import type { BudgetTab } from '@/lib/period';
import { budgetHref, budgetParams, budgetTab } from '@/lib/period';

export const metadata: Metadata = { title: 'Budget' };

export default async function BudgetPage({ searchParams }: PageProps<'/budget'>) {
  const search = await searchParams;
  const params = budgetParams(search);
  const tab = budgetTab(search);
  // Keyed by the month, so another month shows skeletons. A refresh after a save keeps the
  // key, so the figures update in place. The tab is not in the key: switching it is instant.
  return (
    <Suspense key={params.month ?? 'current'} fallback={<BudgetSkeleton />}>
      <Budget params={params} tab={tab} />
    </Suspense>
  );
}

async function Budget({ params, tab }: { params: BudgetsGetParams; tab: BudgetTab }) {
  const [overview, categories, config] = await Promise.all([
    loadOrLeave(() => serverApi((options) => budgetsGet(params, options)), {
      hasParams: params.month !== undefined,
      fallback: budgetHref(undefined, tab),
    }),
    serverApi(categoriesList),
    serverApi(systemConfig),
  ]);
  return (
    <BudgetView
      overview={overview}
      categories={categories}
      earliestDate={config.earliest_transaction_date}
      tab={tab}
      addressMonth={params.month ?? undefined}
    />
  );
}
