import { Wallet } from 'lucide-react';
import type { Metadata } from 'next';

import { transactionsStats } from '@/api';
import { PageHeader } from '@/components/layout/PageHeader';
import { EmptyState } from '@/components/ui/EmptyState';
import { AddTransactionButton, TransactionsCard } from '@/features/transactions';
import { currentUser, serverApi } from '@/lib/api/server';
import { firstName } from '@/lib/format';

export const metadata: Metadata = { title: 'Wallet View' };

/** Transactions for now. M3 adds the period, KPIs, donut and emergency fund. */
export default async function WalletPage() {
  const [user, stats] = await Promise.all([currentUser(), serverApi(transactionsStats)]);
  return (
    <>
      <PageHeader title={`Welcome back, ${firstName(user.full_name)}`} />
      {stats.transactions_recorded > 0 ? (
        <TransactionsCard recorded={stats.transactions_recorded} />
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
    </>
  );
}
