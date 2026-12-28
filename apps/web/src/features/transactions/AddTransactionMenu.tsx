'use client';

import { FileUp, PencilLine, Plus } from 'lucide-react';
import { useRef, useSyncExternalStore } from 'react';

import { useTransactionsDelete } from '@/api';
import { Button } from '@/components/ui/Button';
import { Chip } from '@/components/ui/Chip';
import { Dialog } from '@/components/ui/Dialog';
import { EmptyState } from '@/components/ui/EmptyState';
import { Menu, MenuItem } from '@/components/ui/Menu';
import { Tabs } from '@/components/ui/Tabs';
import { useApiMutation } from '@/lib/api/mutation';

import { ManualEntry } from './ManualEntry';
import type { AddWay } from './opener';
import {
  addTransactionStore,
  closeAddTransaction,
  openAddTransaction,
  switchAddTransaction,
} from './opener';

/** The top bar's Add transaction button: a menu, then the dialog on the chosen tab. */
// Statement import comes after launch (ROADMAP.md, M5): the way in stays, marked.
const SOON = <Chip variant="brand">Coming soon</Chip>;

export function AddTransactionMenu() {
  const trigger = useRef<HTMLButtonElement>(null);
  const { way, openedFrom } = useSyncExternalStore(
    addTransactionStore.subscribe,
    addTransactionStore.getSnapshot,
    addTransactionStore.getServerSnapshot,
  );
  // Back to the button that opened it. That may have gone, e.g. an empty page's button
  // after the first save, and then the top bar's.
  const returnFocusTo = () => (openedFrom?.isConnected ? openedFrom : trigger.current);
  // Here, not in the form: Undo stays in its toast after the dialog closes.
  const undo = useApiMutation(useTransactionsDelete, { successMessage: 'Transaction removed' });
  const open = (chosen: AddWay) => openAddTransaction(chosen, trigger.current);

  return (
    <>
      <Menu
        trigger={
          <Button
            ref={trigger}
            icon={<Plus aria-hidden className="size-5 md:size-4" />}
            className="max-md:size-11 max-md:px-0"
          >
            <span className="max-md:sr-only">Add transaction</span>
          </Button>
        }
      >
        <MenuItem
          icon={<PencilLine aria-hidden className="size-5" />}
          title="Manual entry"
          description="Add one income or expense"
          onSelect={() => open('manual')}
        />
        <MenuItem
          icon={<FileUp aria-hidden className="size-5" />}
          title="Upload file"
          badge={SOON}
          description="Bank statement as PDF, CSV or Excel"
          onSelect={() => open('upload')}
        />
      </Menu>
      <Dialog
        title="Add transaction"
        width="wide"
        open={way !== null}
        onOpenChange={(isOpen) => {
          if (!isOpen) closeAddTransaction();
        }}
        returnFocusTo={returnFocusTo}
      >
        {way && (
          <Tabs
            label="How to add"
            value={way}
            onChange={switchAddTransaction}
            tabs={[
              {
                value: 'manual',
                label: 'Manual entry',
                icon: <PencilLine aria-hidden className="size-4" />,
                content: <ManualEntry onUndo={(transactionId) => undo.mutate({ transactionId })} />,
              },
              {
                value: 'upload',
                label: 'Upload file',
                icon: <FileUp aria-hidden className="size-4" />,
                badge: SOON,
                content: (
                  <EmptyState
                    icon={<FileUp aria-hidden className="size-6" />}
                    title="Statement upload is coming soon"
                  >
                    Soon you can upload a bank statement and we&apos;ll add its transactions for
                    you. For now, add them one at a time under Manual entry.
                  </EmptyState>
                ),
              },
            ]}
          />
        )}
      </Dialog>
    </>
  );
}
