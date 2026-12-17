'use client';

import { useAuthResendVerification } from '@/api';
import { Button } from '@/components/ui/Button';
import { useApiMutation } from '@/lib/api/mutation';

import { AuthLink } from './AuthLink';
import { AuthMessage } from './AuthMessage';
import { useCooldown } from './useCooldown';

const RESEND_WAIT_SECONDS = 60;

interface CheckEmailProps {
  email: string;
  onUseDifferentEmail: () => void;
}

/** Shown after signing up, whether or not the email already had an account. */
export function CheckEmail({ email, onUseDifferentEmail }: CheckEmailProps) {
  const [secondsLeft, startCooldown] = useCooldown(RESEND_WAIT_SECONDS);
  const resend = useApiMutation(useAuthResendVerification, {
    successMessage: 'Email sent',
    onSuccess: startCooldown,
  });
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
      <Button
        loading={resend.isPending}
        disabled={secondsLeft > 0}
        onClick={() => resend.mutate({ data: { email } })}
      >
        {secondsLeft > 0 ? `Resend in ${secondsLeft}s` : 'Resend email'}
      </Button>
      <Button variant="secondary" onClick={onUseDifferentEmail}>
        Use a different email
      </Button>
      <p className="text-center">
        <AuthLink href="/sign-in">Sign in</AuthLink>
      </p>
    </AuthMessage>
  );
}
