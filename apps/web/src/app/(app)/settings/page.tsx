import type { Metadata } from 'next';
import Link from 'next/link';

import { preferencesGet } from '@/api';
import { PageHeader } from '@/components/layout/PageHeader';
import { Settings } from '@/features/settings';
import { currentUser, serverApi } from '@/lib/api/server';

export const metadata: Metadata = { title: 'Settings' };

export default async function SettingsPage() {
  const [user, preferences] = await Promise.all([currentUser(), serverApi(preferencesGet)]);
  return (
    <>
      <PageHeader title="Settings">
        App preferences. Personal details live in{' '}
        <Link href="/profile" className="text-ink underline">
          Profile
        </Link>
        .
      </PageHeader>
      <Settings user={user} preferences={preferences} />
    </>
  );
}
