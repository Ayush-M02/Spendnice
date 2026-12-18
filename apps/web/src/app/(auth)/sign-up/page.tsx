import type { Metadata } from 'next';
import { redirect } from 'next/navigation';

import { systemConfig } from '@/api';
import { AuthCard, SignUp } from '@/features/auth';
import { isSignedIn, serverApi } from '@/lib/api/server';

export const metadata: Metadata = { title: 'Create your account' };

export default async function SignUpPage() {
  if (await isSignedIn()) redirect('/wallet');
  const config = await serverApi(systemConfig);
  return (
    <AuthCard>
      <SignUp withGoogle={config.google_sign_in} />
    </AuthCard>
  );
}
