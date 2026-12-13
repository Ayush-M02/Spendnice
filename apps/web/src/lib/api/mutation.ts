'use client';

import type { UseMutationOptions, UseMutationResult } from '@tanstack/react-query';
import { useQueryClient } from '@tanstack/react-query';
import { useRouter } from 'next/navigation';

import { showToast } from '@/lib/toast';

import type { ApiError } from './errors';

type GeneratedHook<TData, TVariables> = (options: {
  mutation: UseMutationOptions<TData, ApiError, TVariables>;
}) => UseMutationResult<TData, ApiError, TVariables>;

interface ApiMutationOptions<TData> {
  /** Toast shown on success. */
  successMessage?: string | ((data: TData) => string);
  onSuccess?: (data: TData) => void;
  /** Return true if the form showed the error, e.g. `(e) => applyFieldErrors(form, e)`. */
  onError?: (error: ApiError) => boolean;
}

/**
 * Wrap a generated mutation hook: toasts, field errors, and fresh data afterwards.
 * `const save = useApiMutation(useTransactionsCreate, { successMessage: 'Transaction saved' })`
 */
export function useApiMutation<TData, TVariables>(
  useGeneratedMutation: GeneratedHook<TData, TVariables>,
  { successMessage, onSuccess, onError }: ApiMutationOptions<TData> = {},
): UseMutationResult<TData, ApiError, TVariables> {
  const router = useRouter();
  const queryClient = useQueryClient();

  return useGeneratedMutation({
    mutation: {
      onSuccess: async (data) => {
        if (successMessage !== undefined) {
          const title = typeof successMessage === 'string' ? successMessage : successMessage(data);
          showToast({ variant: 'success', title });
        }
        onSuccess?.(data);
        // Server components and cached queries both show data this may have changed.
        router.refresh();
        await queryClient.invalidateQueries();
      },
      onError: (error) => {
        if (!onError?.(error)) showToast({ variant: 'error', title: error.message });
      },
    },
  });
}
