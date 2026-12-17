import type { Metadata } from 'next';

import { AuthCard, SignUp } from '@/features/auth';

export const metadata: Metadata = { title: 'Create your account' };

export default function SignUpPage() {
  return (
    <AuthCard>
      <SignUp />
    </AuthCard>
  );
}
