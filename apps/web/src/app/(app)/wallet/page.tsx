import { Wallet } from 'lucide-react';
import type { Metadata } from 'next';
import { redirect } from 'next/navigation';
import { Suspense } from 'react';

import type { WalletSummary, WalletSummaryParams } from '@/api';
import { categoriesList, emergencyFundGet, walletSummary } from '@/api';
import { PageHeader } from '@/components/layout/PageHeader';
import { EmptyState } from '@/components/ui/EmptyState';
import { EmergencyFundCard } from '@/features/emergency-fund';
import { AddTransactionButton, TransactionsCard } from '@/features/transactions';
import {
  BalanceBand,
  PeriodFilter,
  periodDays,
  periodLabel,
  SpendDonut,
  WalletSkeleton,
} from '@/features/wallet';
import { ApiError } from '@/lib/api/errors';
import { currentUser, serverApi } from '@/lib/api/server';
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
    loadSummary(params),
    serverApi(categoriesList),
    serverApi(emergencyFundGet),
  ]);
  const { period } = summary;
  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title={title}
        action={
          summary.first_transaction_date && (
            <PeriodFilter
              period={period}
              today={summary.today}
              firstTransactionDate={summary.first_transaction_date}
            />
          )
        }
      >
        {summary.first_transaction_date && (
          <>
            Showing <b className="font-semibold text-ink">{periodLabel(period)}</b> ·{' '}
            {periodDays(period)}
          </>
        )}
      </PageHeader>
      {summary.first_transaction_date ? (
        <>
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
        </>
      ) : (
        <EmptyState
          icon={<Wallet aria-hidden className="size-7" />}
          title="Let’s build your money picture"
          actions={<AddTransactionButton />}
        >
          <p>Spendnice needs a few transactions before it can show where your money goes.</p>
          <ol className="mt-3 list-decimal pl-5 text-left">
            <li>Add or upload transactions</li>
            <li>Set a monthly budget</li>
            <li>Check your emergency fund cover</li>
          </ol>
        </EmptyState>
      )}
    </div>
  );
}

/** A period the API refuses, such as an old link or a hand-edited one, leads to this month. */
async function loadSummary(params: WalletSummaryParams): Promise<WalletSummary> {
  try {
    return await serverApi((options) => walletSummary(params, options));
  } catch (error) {
    const refused = error instanceof ApiError && error.code === 'VALIDATION_FAILED';
    if (!refused || Object.keys(params).length === 0) throw error;
  }
  redirect('/wallet');
}
