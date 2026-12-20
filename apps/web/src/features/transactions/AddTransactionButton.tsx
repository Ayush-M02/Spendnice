'use client';

import { Plus } from 'lucide-react';

import { Button } from '@/components/ui/Button';

import { openAddTransaction } from './opener';

/** Opens Add transaction on Manual entry, e.g. from an empty page. */
export function AddTransactionButton() {
  return (
    <Button
      icon={<Plus aria-hidden className="size-4" />}
      onClick={(event) => openAddTransaction('manual', event.currentTarget)}
    >
      Add a transaction
    </Button>
  );
}
