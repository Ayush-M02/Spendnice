import type { Metadata } from 'next';

import { profileGet, systemConfig } from '@/api';
import { Profile } from '@/features/profile';
import { currentUser, serverApi } from '@/lib/api/server';

export const metadata: Metadata = { title: 'Profile' };

export default async function ProfilePage() {
  const [user, profile, config] = await Promise.all([
    currentUser(),
    serverApi(profileGet),
    serverApi(systemConfig),
  ]);
  return <Profile user={user} profile={profile} maxPhotoBytes={config.max_profile_photo_bytes} />;
}
