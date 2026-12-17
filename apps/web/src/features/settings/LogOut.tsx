'use client';

import { useAuthSignOut } from '@/api';
import { Button } from '@/components/ui/Button';
import { ConfirmDialog } from '@/components/ui/Dialog';
import { showToast } from '@/lib/toast';
import { useLeaveApp } from '@/lib/useLeaveApp';

export function LogOut() {
  const leaveApp = useLeaveApp();
  // Not `useApiMutation`, which would refresh a page that no longer has a session.
  const signOut = useAuthSignOut({
    mutation: {
      onSuccess: leaveApp,
      onError: (error) => showToast({ variant: 'error', title: error.message }),
    },
  });
  return (
    <ConfirmDialog
      title="Log out of Spendnice?"
      confirmLabel="Log out"
      isPending={signOut.isPending || signOut.isSuccess}
      onConfirm={() => signOut.mutate()}
      trigger={
        <Button variant="danger" size="sm">
          Log out
        </Button>
      }
    >
      Your data stays safe. You’ll need your email and password to sign back in.
    </ConfirmDialog>
  );
}
