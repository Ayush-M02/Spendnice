'use client';

import { X } from 'lucide-react';

import type { CategoryDetail, CategoryDetails, PeriodDetails } from '@/api';
import { useWalletCategory } from '@/api';
import { PAYMENT_METHOD_LABELS, showTransactions } from '@/features/transactions';
import { CategoryIcon } from '@/components/category/CategoryIcon';
import { Banner } from '@/components/ui/Banner';
import { Button } from '@/components/ui/Button';
import { Skeleton } from '@/components/ui/Skeleton';
import { formatCount, formatDateShort, formatINR, formatTenths } from '@/lib/format';
import { paramsOf } from '@/lib/period';

import { comparedWith } from './labels';

interface CategoryPanelProps {
  category: CategoryDetails;
  period: PeriodDetails;
  onClose: () => void;
}

/** One category in the period: its figures, its change and its newest transactions (§4.3). */
export function CategoryPanel({ category, period, onClose }: CategoryPanelProps) {
  // One retry, then Try again, rather than leaving someone waiting.
  const detail = useWalletCategory(category.id, paramsOf(period), { query: { retry: 1 } });
  return (
    <section
      aria-label={`${category.name} details`}
      className="flex flex-col gap-3 rounded-md bg-surface-2 p-4"
    >
      <header className="flex items-center justify-between gap-3">
        <h3 className="inline-flex items-center gap-2 text-body-strong">
          <CategoryIcon category={category} size="sm" />
          {category.name}
        </h3>
        <button
          type="button"
          aria-label="Close category details"
          onClick={onClose}
          className="inline-grid size-11 place-items-center rounded-pill text-ink-2 hover:bg-hover md:size-8"
        >
          <X aria-hidden className="size-4" />
        </button>
      </header>
      {detail.data ? (
        <Figures detail={detail.data} period={period} />
      ) : detail.isError ? (
        <div className="flex flex-col items-start gap-3">
          <Banner variant="error">
            We couldn&apos;t load this category. Check your connection.
          </Banner>
          <Button variant="secondary" size="sm" onClick={() => void detail.refetch()}>
            Try again
          </Button>
        </div>
      ) : (
        <div aria-busy className="flex flex-col gap-2">
          <p role="status" className="sr-only">
            Loading
          </p>
          <Skeleton className="h-5 w-3/4" />
          {[0, 1, 2].map((row) => (
            <Skeleton key={row} className="h-8" />
          ))}
        </div>
      )}
    </section>
  );
}

function Figures({ detail, period }: { detail: CategoryDetail; period: PeriodDetails }) {
  const count = detail.transaction_count;
  const against = comparedWith(period, detail.compared_with);
  const change = detail.change_paise;
  return (
    <>
      <p className="text-ink-2">
        {formatINR(detail.amount_paise)} across {formatCount(count)}{' '}
        {count === 1 ? 'transaction' : 'transactions'}, {formatTenths(detail.share_tenths)} of
        spending.
        {change !== null &&
          (change === 0
            ? ` The same as ${against}.`
            : ` ${change > 0 ? 'Up' : 'Down'} ${formatINR(Math.abs(change))} on ${against}.`)}
      </p>
      <table className="w-full text-left">
        <caption className="sr-only">Newest transactions</caption>
        <tbody>
          {detail.transactions.map((transaction) => (
            <tr key={transaction.id} className="border-t border-line first:border-t-0">
              <td className="py-2 pr-3 text-small whitespace-nowrap text-ink-2">
                {formatDateShort(transaction.date)}
              </td>
              <td className="w-full py-2 pr-3 text-ink-2">
                {transaction.payment_method && PAYMENT_METHOD_LABELS[transaction.payment_method]}
              </td>
              <td className="py-2 text-right whitespace-nowrap text-expense tabular-nums">
                {formatINR(transaction.amount_paise, { sign: 'expense' })}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <div className="flex flex-wrap items-center gap-3">
        <Button variant="secondary" size="sm" onClick={() => showTransactions(detail.category_id)}>
          {count === 1 ? 'See it in history' : `See all ${formatCount(count)} in history`}
        </Button>
        {count > detail.transactions.length && (
          <p className="text-small text-ink-2">
            Showing the newest {formatCount(detail.transactions.length)} of {formatCount(count)}.
          </p>
        )}
      </div>
    </>
  );
}
