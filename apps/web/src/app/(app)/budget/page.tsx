import type { Metadata } from 'next';
import { Suspense } from 'react';

import { alertsGet, budgetsGet, budgetsVsActual, categoriesList, systemConfig } from '@/api';
import { BudgetSkeleton, BudgetView } from '@/features/budgets';
import { loadOrLeave, serverApi } from '@/lib/api/server';
import type { BudgetAddress } from '@/lib/period';
import { budgetAddress, budgetHref } from '@/lib/period';

export const metadata: Metadata = { title: 'Budget' };

export default async function BudgetPage({ searchParams }: PageProps<'/budget'>) {
  const address = budgetAddress(await searchParams);
  // Keyed by the month, so another month shows skeletons. A refresh after a save keeps the
  // key, so the figures update in place. The tabs are not in the key: switching is instant.
  return (
    <Suspense key={address.month ?? 'current'} fallback={<BudgetSkeleton />}>
      <Budget address={address} />
    </Suspense>
  );
}

async function Budget({ address }: { address: BudgetAddress }) {
  const params = address.month ? { month: address.month } : {};
  const [[overview, alerts, vsActual], categories, config] = await Promise.all([
    // One load for the month, so a month the API refuses leaves once, whichever call says so.
    loadOrLeave(
      () =>
        Promise.all([
          serverApi((options) => budgetsGet(params, options)),
          serverApi((options) => alertsGet(params, options)),
          serverApi((options) => budgetsVsActual(params, options)),
        ]),
      {
        hasParams: address.month !== undefined,
        fallback: budgetHref({ ...address, month: undefined }),
      },
    ),
    serverApi(categoriesList),
    serverApi(systemConfig),
  ]);
  return (
    <BudgetView
      overview={overview}
      alerts={alerts}
      vsActual={vsActual}
      categories={categories}
      earliestDate={config.earliest_transaction_date}
      address={address}
    />
  );
}
