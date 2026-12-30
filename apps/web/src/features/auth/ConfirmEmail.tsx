'use client';

import { useState } from 'react';

import { useAuthConfirmEmail } from '@/api';
import { Button, ButtonLink } from '@/components/ui/Button';
import type { ApiError } from '@/lib/api/errors';
import { useApiMutation } from '@/lib/api/mutation';

import { AuthHeading } from './AuthHeading';
import { AuthMessage } from './AuthMessage';
import { useLinkToken } from './useLinkToken';

type Result =
  | { kind: 'ready' }
  | { kind: 'changed' }
  | { kind: 'expired' }
  | { kind: 'failed'; error: ApiError };

// Signed out, /profile leads to sign-in, which is the right next step there too.
const toProfile = (
  <ButtonLink href="/profile" variant="secondary">
    Go to Profile
  </ButtonLink>
);

/** Uses the link sent to a new address, once the person confirms. */
export function ConfirmEmail() {
  const token = useLinkToken();
  const [result, setResult] = useState<Result>({ kind: 'ready' });
  const { mutate: confirm, isPending } = useApiMutation(useAuthConfirmEmail, {
    onSuccess: () => setResult({ kind: 'changed' }),
    onError: (error) => {
      setResult(error.code === 'LINK_EXPIRED' ? { kind: 'expired' } : { kind: 'failed', error });
      return true;
    },
  });

  if (token === null) {
    return (
      <AuthMessage
        kind="problem"
        title="This link is incomplete"
        body="Open the link from your email again, or copy all of it into the address bar."
      >
        {toProfile}
      </AuthMessage>
    );
  }
  switch (result.kind) {
    case 'ready':
      // A click, not the page opening: someone else may have asked for this link to be sent.
      return (
        <>
          <AuthHeading title="Confirm your new email">
            Only confirm if you asked for this. The account will move to this address, and Google
            sign-in will be unlinked.
          </AuthHeading>
          <Button
            loading={isPending}
            disabled={!token}
            onClick={() => {
              if (token) confirm({ data: { token } });
            }}
          >
            Confirm this email
          </Button>
        </>
      );
    case 'changed':
      return (
        <AuthMessage
          kind="success"
          title="Your email has changed"
          body="Use your new email the next time you sign in."
        >
          <ButtonLink href="/profile">Go to Profile</ButtonLink>
        </AuthMessage>
      );
    case 'expired':
      return (
        <AuthMessage
          kind="problem"
          title="This link has expired"
          body="Links to confirm a new email work for 24 hours, and only the newest one works. Ask again from your Profile."
        >
          {toProfile}
        </AuthMessage>
      );
    case 'failed':
      return (
        <AuthMessage
          kind="problem"
          title="We couldn’t change your email"
          body={result.error.message}
        >
          {result.error.code !== 'EMAIL_TAKEN' && (
            <Button
              loading={isPending}
              onClick={() => {
                if (token) confirm({ data: { token } });
              }}
            >
              Try again
            </Button>
          )}
          {toProfile}
        </AuthMessage>
      );
  }
}
