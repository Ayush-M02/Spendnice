import type { Metadata } from 'next';

import { AuthCard, ForgotPassword } from '@/features/auth';

export const metadata: Metadata = { title: 'Forgot password' };

export default function ForgotPasswordPage() {
  return (
    <AuthCard>
      <ForgotPassword />
    </AuthCard>
  );
}
