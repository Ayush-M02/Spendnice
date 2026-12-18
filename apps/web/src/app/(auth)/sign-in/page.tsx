import type { Metadata } from 'next';
import { redirect } from 'next/navigation';

import { AuthCard, SignIn } from '@/features/auth';
import { isSignedIn } from '@/lib/api/server';

export const metadata: Metadata = { title: 'Sign in' };

export default async function SignInPage() {
  if (await isSignedIn()) redirect('/wallet');
  return (
    <AuthCard>
      <SignIn />
    </AuthCard>
  );
}
