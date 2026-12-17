import type { Metadata } from 'next';

import { profileGet } from '@/api';
import { Profile } from '@/features/profile';
import { currentUser, serverApi } from '@/lib/api/server';

export const metadata: Metadata = { title: 'Profile' };

export default async function ProfilePage() {
  const [user, profile] = await Promise.all([currentUser(), serverApi(profileGet)]);
  return <Profile user={user} profile={profile} />;
}
