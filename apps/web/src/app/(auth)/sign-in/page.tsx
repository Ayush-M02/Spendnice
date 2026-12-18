import type { Metadata } from 'next';
import { redirect } from 'next/navigation';

import { systemConfig } from '@/api';
import { AuthCard, isGoogleProblem, SignIn } from '@/features/auth';
import { isSignedIn, serverApi } from '@/lib/api/server';

export const metadata: Metadata = { title: 'Sign in' };

export default async function SignInPage({ searchParams }: PageProps<'/sign-in'>) {
  if (await isSignedIn()) redirect('/wallet');
  const [config, { google_error: googleError }] = await Promise.all([
    serverApi(systemConfig),
    searchParams,
  ]);
  return (
    <AuthCard>
      <SignIn
        withGoogle={config.google_sign_in}
        googleProblem={isGoogleProblem(googleError) ? googleError : undefined}
      />
    </AuthCard>
  );
}
