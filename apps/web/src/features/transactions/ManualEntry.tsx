'use client';

import { useCategoriesList, useProfileGet, useSystemConfig } from '@/api';
import { Banner } from '@/components/ui/Banner';
import { Button } from '@/components/ui/Button';
import { todayIn } from '@/lib/dates';

import { ManualEntryForm } from './ManualEntryForm';

// Categories and limits only change with a release; the time zone rarely. One retry, then
// the dialog offers Try again rather than leaving someone waiting.
const FOREVER = { query: { staleTime: Infinity, retry: 1 } };
const A_WHILE = { query: { staleTime: 5 * 60_000, retry: 1 } };

/** The entry form, once what it needs has loaded. */
export function ManualEntry({ onUndo }: { onUndo: (transactionId: string) => void }) {
  const categories = useCategoriesList(FOREVER);
  const config = useSystemConfig(FOREVER);
  const profile = useProfileGet(A_WHILE);
  const queries = [categories, config, profile];

  if (queries.some((query) => query.isError)) {
    return (
      <div className="flex flex-col items-start gap-3">
        <Banner variant="error">We couldn&apos;t open the form. Check your connection.</Banner>
        <Button
          variant="secondary"
          onClick={() => queries.forEach((query) => query.isError && void query.refetch())}
        >
          Try again
        </Button>
      </div>
    );
  }
  if (!categories.data || !config.data || !profile.data) {
    return (
      <div aria-busy className="grid gap-4 md:grid-cols-2">
        <p role="status" className="sr-only">
          Loading
        </p>
        {Array.from({ length: 6 }, (_, index) => (
          <div key={index} className="h-12 animate-pulse rounded-pill bg-hover" />
        ))}
      </div>
    );
  }
  return (
    <ManualEntryForm
      categories={categories.data}
      today={todayIn(profile.data.timezone)}
      earliestDate={config.data.earliest_transaction_date}
      maxReceiptBytes={config.data.max_attachment_bytes}
      onUndo={onUndo}
    />
  );
}
