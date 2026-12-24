import { PageHeader } from '@/components/layout/PageHeader';
import { Skeleton } from '@/components/ui/Skeleton';

import { BUDGET_INTRO } from './BudgetView';

/** The Budget page's shape while its figures load. */
export function BudgetSkeleton() {
  return (
    <div aria-busy className="flex flex-col gap-6">
      <p role="status" className="sr-only">
        Loading
      </p>
      <PageHeader title="Budget" action={<Skeleton className="h-12 w-60 rounded-pill" />}>
        {BUDGET_INTRO}
      </PageHeader>
      <div className="grid gap-6 rounded-lg bg-surface p-5 shadow-card xl:grid-cols-12">
        <div className="flex gap-3 xl:col-span-12">
          <Skeleton className="h-8 w-24" />
          <Skeleton className="h-8 w-32" />
        </div>
        <div className="flex flex-col gap-4 xl:col-span-5">
          <Skeleton className="h-6 w-48" />
          <Skeleton className="h-12" />
          <div className="grid gap-4 sm:grid-cols-2">
            <Skeleton className="h-12" />
            <Skeleton className="h-12" />
          </div>
          <Skeleton className="h-11 w-36 rounded-pill" />
        </div>
        <div className="flex flex-col gap-3 xl:col-span-7">
          <Skeleton className="h-6 w-56" />
          <div className="grid gap-3">
            {[0, 1, 2].map((kpi) => (
              <Skeleton key={kpi} className="h-24" />
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
