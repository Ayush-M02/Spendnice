import type { Metadata } from 'next';

import { AuthCard, VerifyEmail } from '@/features/auth';

export const metadata: Metadata = { title: 'Verify your email' };

export default function VerifyEmailPage() {
  return (
    <AuthCard>
      <VerifyEmail />
    </AuthCard>
  );
}
