'use client';

import { Button } from '@/components/ui/Button';

import { AuthLink } from './AuthLink';
import { AuthMessage } from './AuthMessage';
import { ResendButton } from './ResendButton';

interface CheckEmailProps {
  email: string;
  onUseDifferentEmail: () => void;
}

/** Shown after signing up, whether or not the email already had an account. */
export function CheckEmail({ email, onUseDifferentEmail }: CheckEmailProps) {
  return (
    <AuthMessage
      kind="mail"
      title="Check your email"
      body={
        <>
          We sent a verification link to <strong className="text-ink">{email}</strong>. It works for
          24 hours.
        </>
      }
    >
      <p className="text-small text-ink-3">
        Can’t find it? Look in Spam or Promotions. You can use Spendnice right away, but you need to
        verify before uploading statements.
      </p>
      <ResendButton email={email} />
      <Button variant="secondary" onClick={onUseDifferentEmail}>
        Use a different email
      </Button>
      <p className="text-center">
        <AuthLink href="/sign-in">Sign in</AuthLink>
      </p>
    </AuthMessage>
  );
}
