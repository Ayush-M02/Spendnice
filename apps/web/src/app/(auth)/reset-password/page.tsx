import type { Metadata } from 'next';

import { AuthCard, ResetPassword } from '@/features/auth';

export const metadata: Metadata = { title: 'Set a new password' };

export default function ResetPasswordPage() {
  return (
    <AuthCard>
      <ResetPassword />
    </AuthCard>
  );
}
