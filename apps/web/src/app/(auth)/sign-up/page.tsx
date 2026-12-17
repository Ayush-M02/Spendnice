import type { Metadata } from 'next';
import { redirect } from 'next/navigation';

import { AuthCard, SignUp } from '@/features/auth';
import { isSignedIn } from '@/lib/api/server';

export const metadata: Metadata = { title: 'Create your account' };

export default async function SignUpPage() {
  if (await isSignedIn()) redirect('/wallet');
  return (
    <AuthCard>
      <SignUp />
    </AuthCard>
  );
}
