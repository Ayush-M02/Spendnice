'use client';

import { useQueryClient } from '@tanstack/react-query';
import { useRouter } from 'next/navigation';
import { useCallback } from 'react';

/**
 * Load everything on screen again, because the saved data may have changed. Server components
 * and cached queries both show it. What someone has typed stays.
 */
export function useRefreshAll(): () => Promise<void> {
  const router = useRouter();
  const queryClient = useQueryClient();
  return useCallback(() => {
    router.refresh();
    return queryClient.invalidateQueries();
  }, [router, queryClient]);
}
