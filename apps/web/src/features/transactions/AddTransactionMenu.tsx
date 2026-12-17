'use client';

import { FileUp, PencilLine, Plus } from 'lucide-react';

import { Button } from '@/components/ui/Button';
import { Menu, MenuItem } from '@/components/ui/Menu';
import { showToast } from '@/lib/toast';

/** A stub until M2 adds the entry form and M5 the upload. */
const sayComingSoon = (title: string) => showToast({ variant: 'info', title });

export function AddTransactionMenu() {
  return (
    <Menu
      trigger={
        <Button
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
        onSelect={() => sayComingSoon('Manual entry is coming soon.')}
      />
      <MenuItem
        icon={<FileUp aria-hidden className="size-5" />}
        title="Upload file"
        description="Bank statement as PDF, CSV or Excel"
        onSelect={() => sayComingSoon('Uploading statements is coming soon.')}
      />
    </Menu>
  );
}
