'use client';

import type { ComponentProps } from 'react';

import { useAuthResendVerification } from '@/api';
import { Button } from '@/components/ui/Button';
import { useApiMutation } from '@/lib/api/mutation';

import { useCooldown } from './useCooldown';

const RESEND_WAIT_SECONDS = 60;

interface ResendButtonProps extends Pick<ComponentProps<typeof Button>, 'variant' | 'size'> {
  email: string;
}

/** Sends the verification email again, at most once a minute. */
export function ResendButton({ email, ...look }: ResendButtonProps) {
  const [secondsLeft, startCooldown] = useCooldown(RESEND_WAIT_SECONDS);
  const resend = useApiMutation(useAuthResendVerification, {
    successMessage: 'Email sent',
    onSuccess: startCooldown,
  });
  return (
    <Button
      {...look}
      loading={resend.isPending}
      disabled={secondsLeft > 0}
      onClick={() => resend.mutate({ data: { email } })}
    >
      {secondsLeft > 0 ? `Resend in ${secondsLeft}s` : 'Resend email'}
    </Button>
  );
}
