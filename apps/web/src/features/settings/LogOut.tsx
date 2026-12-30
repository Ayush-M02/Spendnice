'use client';

import type { ReactNode, RefObject } from 'react';

import { useAuthSignOut } from '@/api';
import { Button } from '@/components/ui/Button';
import { ConfirmDialog } from '@/components/ui/Dialog';
import { showToast } from '@/lib/toast';
import { useLeaveApp } from '@/lib/useLeaveApp';

interface LogOutDialogProps {
  /** The button that opens it. Leave it out and pass `open` to open it from code. */
  trigger?: ReactNode;
  open?: boolean;
  onOpenChange?: (open: boolean) => void;
  /** Where the focus goes back to when there is no trigger. */
  returnFocusTo?: RefObject<HTMLElement | null>;
}

/** Asks before logging out, then leaves the app. */
export function LogOutDialog({ trigger, open, onOpenChange, returnFocusTo }: LogOutDialogProps) {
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
      {...(trigger !== undefined && { trigger })}
      {...(open !== undefined && { open })}
      {...(onOpenChange && { onOpenChange })}
      {...(returnFocusTo && { returnFocusTo })}
    >
      Your data stays safe. You’ll need your email and password to sign back in.
    </ConfirmDialog>
  );
}

/** Settings' Log out button. */
export function LogOut() {
  return (
    <LogOutDialog
      trigger={
        <Button variant="danger" size="sm">
          Log out
        </Button>
      }
    />
  );
}
