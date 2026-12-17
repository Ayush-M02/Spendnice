import type { Metadata } from 'next';

import { AuthCard, SignIn } from '@/features/auth';

export const metadata: Metadata = { title: 'Sign in' };

export default function SignInPage() {
  return (
    <AuthCard>
      <SignIn />
    </AuthCard>
  );
}
