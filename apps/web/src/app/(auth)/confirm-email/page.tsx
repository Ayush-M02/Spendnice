import type { Metadata } from 'next';

import { AuthCard, ConfirmEmail } from '@/features/auth';

export const metadata: Metadata = { title: 'Confirm your new email' };

export default function ConfirmEmailPage() {
  return (
    <AuthCard>
      <ConfirmEmail />
    </AuthCard>
  );
}
