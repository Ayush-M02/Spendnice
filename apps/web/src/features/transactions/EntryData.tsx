'use client';

import type { ReactNode } from 'react';

import type { CategoryDetails } from '@/api';
import { useCategoriesList, useProfileGet, useSystemConfig } from '@/api';
import { Banner } from '@/components/ui/Banner';
import { Button } from '@/components/ui/Button';
import { todayIn } from '@/lib/dates';

/** What a transaction form needs besides the transaction. */
export interface EntryData {
  categories: readonly CategoryDetails[];
  today: string;
  earliestDate: string;
  maxReceiptBytes: number;
}

// Categories and limits only change with a release; the time zone rarely. One retry, then
// the form offers Try again rather than leaving someone waiting.
const FOREVER = { query: { staleTime: Infinity, retry: 1 } };
const A_WHILE = { query: { staleTime: 5 * 60_000, retry: 1 } };

/** The categories, for showing transactions. Shared with the forms, so loaded once. */
export const useCategories = () => useCategoriesList(FOREVER);

/** Shows `children` once what the forms need has loaded, with loading and error states. */
export function WithEntryData({ children }: { children: (data: EntryData) => ReactNode }) {
  const categories = useCategories();
  const config = useSystemConfig(FOREVER);
  const profile = useProfileGet(A_WHILE);
  const queries = [categories, config, profile];

  // Only when there is nothing to show: a failed refresh after a save keeps the form, and
  // whatever is being typed in it.
  const failed = queries.filter((query) => query.isError && query.data === undefined);
  if (failed.length > 0) {
    return (
      <div className="flex flex-col items-start gap-3">
        <Banner variant="error">We couldn&apos;t open the form. Check your connection.</Banner>
        <Button variant="secondary" onClick={() => failed.forEach((query) => void query.refetch())}>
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
  return children({
    categories: categories.data,
    today: todayIn(profile.data.timezone),
    earliestDate: config.data.earliest_transaction_date,
    maxReceiptBytes: config.data.max_attachment_bytes,
  });
}
