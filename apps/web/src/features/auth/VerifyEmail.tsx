'use client';

import { useEffect, useState } from 'react';

import { useAuthRenewVerification, useAuthVerifyEmail } from '@/api';
import { Button, ButtonLink } from '@/components/ui/Button';
import type { ApiError } from '@/lib/api/errors';
import { useApiMutation } from '@/lib/api/mutation';

import { AuthHeading } from './AuthHeading';
import { AuthMessage } from './AuthMessage';
import { useLinkToken } from './useLinkToken';

type Result =
  | { kind: 'checking' }
  | { kind: 'verified' }
  | { kind: 'already-verified' }
  | { kind: 'expired' }
  | { kind: 'renewed' }
  | { kind: 'failed'; error: ApiError };

const backToSignIn = (
  <ButtonLink href="/sign-in" variant="secondary">
    Back to sign in
  </ButtonLink>
);

/** Uses the emailed link as soon as the page opens. */
export function VerifyEmail() {
  const token = useLinkToken();
  const [result, setResult] = useState<Result>({ kind: 'checking' });
  const { mutate: verify, isPending: isVerifying } = useApiMutation(useAuthVerifyEmail, {
    onSuccess: () => setResult({ kind: 'verified' }),
    onError: (error) => {
      setResult(error.code === 'LINK_EXPIRED' ? { kind: 'expired' } : { kind: 'failed', error });
      return true;
    },
  });
  const renew = useApiMutation(useAuthRenewVerification, {
    onSuccess: ({ next_step }) =>
      setResult({ kind: next_step === 'sign_in' ? 'already-verified' : 'renewed' }),
  });

  useEffect(() => {
    if (token) verify({ data: { token } });
  }, [token, verify]);

  if (token === null) {
    return (
      <AuthMessage
        kind="problem"
        title="This link is incomplete"
        body="Open the link from your email again, or copy all of it into the address bar."
      >
        {backToSignIn}
      </AuthMessage>
    );
  }
  switch (result.kind) {
    case 'checking':
      return (
        <div role="status">
          <AuthHeading title="Verifying your email">This takes a moment.</AuthHeading>
        </div>
      );
    case 'verified':
      return (
        <AuthMessage
          kind="success"
          title="You’re all set"
          body="Your email is verified. Let’s add your first transaction."
        >
          <ButtonLink href="/wallet">Go to Wallet View</ButtonLink>
        </AuthMessage>
      );
    case 'already-verified':
      return (
        <AuthMessage
          kind="success"
          title="You’re already verified"
          body="There’s nothing more to do. Sign in to carry on."
        >
          <ButtonLink href="/sign-in">Sign in</ButtonLink>
        </AuthMessage>
      );
    case 'renewed':
      return (
        <AuthMessage
          kind="mail"
          title="Check your email"
          body="We sent you a new verification link. It works for 24 hours."
        >
          {backToSignIn}
        </AuthMessage>
      );
    case 'expired':
      return (
        <AuthMessage
          kind="problem"
          title="This link has expired"
          body="Verification links work for 24 hours and only once. Get a fresh one below."
        >
          <Button
            loading={renew.isPending}
            onClick={() => {
              if (token) renew.mutate({ data: { token } });
            }}
          >
            Send a new link
          </Button>
          {backToSignIn}
        </AuthMessage>
      );
    case 'failed':
      return (
        <AuthMessage
          kind="problem"
          title="We couldn’t verify your email"
          body={result.error.message}
        >
          <Button
            loading={isVerifying}
            onClick={() => {
              if (token) verify({ data: { token } });
            }}
          >
            Try again
          </Button>
          {backToSignIn}
        </AuthMessage>
      );
  }
}
