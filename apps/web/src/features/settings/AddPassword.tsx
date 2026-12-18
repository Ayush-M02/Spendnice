'use client';

import { useAuthForgotPassword } from '@/api';
import { Button } from '@/components/ui/Button';
import { useApiMutation } from '@/lib/api/mutation';

/** For people who only sign in with Google: a reset link sets their first password. */
export function AddPassword({ email }: { email: string }) {
  const send = useApiMutation(useAuthForgotPassword, {
    successMessage: 'Check your inbox for a link to set a password.',
  });
  return (
    <Button
      variant="secondary"
      size="sm"
      loading={send.isPending}
      onClick={() => send.mutate({ data: { email } })}
    >
      Email me a link
    </Button>
  );
}
