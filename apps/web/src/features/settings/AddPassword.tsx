'use client';

import { useAuthForgotPassword } from '@/api';
import { Button } from '@/components/ui/Button';
import { useApiMutation } from '@/lib/api/mutation';

interface AddPasswordProps {
  email: string;
  size?: 'sm' | 'md';
  onSent?: () => void;
}

/** For people who only sign in with Google: a reset link sets their first password. */
export function AddPassword({ email, size = 'sm', onSent }: AddPasswordProps) {
  const send = useApiMutation(useAuthForgotPassword, {
    successMessage: 'Check your inbox for a link to set a password.',
    ...(onSent && { onSuccess: onSent }),
  });
  return (
    <Button
      variant="secondary"
      size={size}
      loading={send.isPending}
      onClick={() => send.mutate({ data: { email } })}
    >
      Email me a link
    </Button>
  );
}
