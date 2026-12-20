import type { Metadata } from 'next';

import { profileGet, systemConfig, transactionsStats } from '@/api';
import { Profile } from '@/features/profile';
import { currentUser, serverApi } from '@/lib/api/server';

export const metadata: Metadata = { title: 'Profile' };

export default async function ProfilePage() {
  const [user, profile, config, stats] = await Promise.all([
    currentUser(),
    serverApi(profileGet),
    serverApi(systemConfig),
    serverApi(transactionsStats),
  ]);
  return (
    <Profile
      user={user}
      profile={profile}
      stats={stats}
      maxPhotoBytes={config.max_profile_photo_bytes}
    />
  );
}
