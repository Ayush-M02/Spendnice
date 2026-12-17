import { Wallet } from 'lucide-react';
import type { Metadata } from 'next';

import { PageHeader } from '@/components/layout/PageHeader';
import { EmptyState } from '@/components/ui/EmptyState';
import { currentUser } from '@/lib/api/server';
import { firstName } from '@/lib/format';

export const metadata: Metadata = { title: 'Wallet View' };

/** The shell's first page. M3 adds its content. */
export default async function WalletPage() {
  const user = await currentUser();
  return (
    <>
      <PageHeader title={`Welcome back, ${firstName(user.full_name)}`} />
      <EmptyState
        icon={<Wallet aria-hidden className="size-7" />}
        title="Let’s build your money picture"
      >
        Soon you can add transactions or upload a bank statement, set a monthly budget, and check
        your emergency fund cover.
      </EmptyState>
    </>
  );
}
