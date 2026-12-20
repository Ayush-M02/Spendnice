'use client';

import { WithEntryData } from './EntryData';
import { ManualEntryForm } from './ManualEntryForm';

/** The entry form, once what it needs has loaded. */
export function ManualEntry({ onUndo }: { onUndo: (transactionId: string) => void }) {
  return <WithEntryData>{(data) => <ManualEntryForm {...data} onUndo={onUndo} />}</WithEntryData>;
}
