import type { Metadata } from 'next';
import { Suspense } from 'react';

import type { WalletSummaryParams } from '@/api';
import { categoriesList, emergencyFundGet, walletSummary } from '@/api';
import { PageHeader } from '@/components/layout/PageHeader';
import { EmergencyFundCard } from '@/features/emergency-fund';
import { TransactionsCard } from '@/features/transactions';
import {
  BalanceBand,
  PeriodFilter,
  periodDays,
  periodLabel,
  SpendDonut,
  WalletSkeleton,
} from '@/features/wallet';
import { currentUser, loadOrLeave, serverApi } from '@/lib/api/server';
import { firstName } from '@/lib/format';
import { periodHref, periodParams } from '@/lib/period';

export const metadata: Metadata = { title: 'Wallet View' };

export default async function WalletPage({ searchParams }: PageProps<'/wallet'>) {
  const params = periodParams(await searchParams);
  const user = await currentUser();
  const title = `Welcome back, ${firstName(user.full_name)}`;
  // Keyed by the period, so a new one shows skeletons. A refresh after a save keeps the key,
  // so the figures update in place.
  return (
    <Suspense key={periodHref(params)} fallback={<WalletSkeleton title={title} />}>
      <WalletView title={title} params={params} />
    </Suspense>
  );
}

async function WalletView({ title, params }: { title: string; params: WalletSummaryParams }) {
  // The categories give the chart its names, colours and icons, so it renders complete.
  const [summary, categories, fund] = await Promise.all([
    loadOrLeave(() => serverApi((options) => walletSummary(params, options)), {
      hasParams: Object.keys(params).length > 0,
      fallback: '/wallet',
    }),
    serverApi(categoriesList),
    serverApi(emergencyFundGet),
  ]);
  const { period } = summary;
  // With no transactions yet, the same page shows, its figures at ₹0 and its charts greyed.
  const hasTransactions = summary.first_transaction_date !== null;
  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title={title}
        action={
          <PeriodFilter
            period={period}
            today={summary.today}
            firstTransactionDate={summary.first_transaction_date ?? summary.today}
          />
        }
      >
        {hasTransactions ? (
          <>
            Showing <b className="font-semibold text-ink">{periodLabel(period)}</b> ·{' '}
            {periodDays(period)}
          </>
        ) : (
          'Add your first transaction with Add transaction, and these fill in.'
        )}
      </PageHeader>
      <BalanceBand summary={summary} />
      <div className="grid items-start gap-6 lg:grid-cols-12">
        <div className="min-w-0 lg:col-span-7">
          <SpendDonut
            spending={summary.categories}
            categories={categories}
            totalPaise={summary.kpis.total_expenses_paise}
            period={period}
          />
        </div>
        <div className="min-w-0 lg:col-span-5">
          <EmergencyFundCard fund={fund} />
        </div>
      </div>
      <TransactionsCard
        key={`${period.date_from}/${period.date_to}`}
        recorded={summary.transactions_recorded}
        dateFrom={period.date_from}
        dateTo={period.date_to}
      />
    </div>
  );
}
