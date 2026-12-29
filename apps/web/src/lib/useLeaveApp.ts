'use client';

import { useQueryClient } from '@tanstack/react-query';
import { useRouter } from 'next/navigation';

import { clearToasts } from './toast';

/** Go to sign-in once the session has ended, dropping everything loaded while it lasted. */
export function useLeaveApp(): () => void {
  const router = useRouter();
  const queryClient = useQueryClient();
  return () => {
    queryClient.clear();
    clearToasts();
    router.replace('/sign-in');
    // Also empties the router's own cache of pages.
    router.refresh();
  };
}
