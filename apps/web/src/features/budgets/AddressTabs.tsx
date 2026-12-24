'use client';

import { useRouter } from 'next/navigation';
import type { ReactNode } from 'react';

import { Tabs } from '@/components/ui/Tabs';
import type { BudgetAddress } from '@/lib/period';
import { budgetHref } from '@/lib/period';
import { useSavedValue } from '@/lib/useSavedValue';

type Field = 'tab' | 'view';

interface AddressTabsProps<F extends Field> {
  /** Where the page is. The tab chosen here is one part of it. */
  address: BudgetAddress;
  field: F;
  label: string;
  tabs: readonly {
    value: BudgetAddress[F];
    label: string;
    icon: ReactNode;
    content: ReactNode;
  }[];
}

/**
 * Tabs whose choice lives in the address, so stepping months keeps it. A tab shows at once;
 * the address follows, and can change it too, such as the sidebar's link to Budget.
 */
export function AddressTabs<F extends Field>({ address, field, label, tabs }: AddressTabsProps<F>) {
  const router = useRouter();
  const [shown, setShown] = useSavedValue(address[field]);
  return (
    <Tabs
      label={label}
      value={shown}
      onChange={(next) => {
        setShown(next);
        router.replace(budgetHref({ ...address, [field]: next }), { scroll: false });
      }}
      tabs={tabs}
    />
  );
}
