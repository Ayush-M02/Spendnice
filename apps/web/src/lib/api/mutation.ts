'use client';

import type { UseMutationOptions, UseMutationResult } from '@tanstack/react-query';

import { showToast } from '@/lib/toast';
import { useLeaveApp } from '@/lib/useLeaveApp';
import { useRefreshAll } from '@/lib/useRefreshAll';

import type { ApiError } from './errors';

/** Any mutation hook that Orval generates, such as `useAuthSignIn`. */
export type GeneratedMutation = (options: never) => {
  mutateAsync: (variables: never) => Promise<unknown>;
};
type MutateOf<THook extends GeneratedMutation> = ReturnType<THook>['mutateAsync'];
export type MutationData<THook extends GeneratedMutation> = Awaited<ReturnType<MutateOf<THook>>>;
export type MutationVariables<THook extends GeneratedMutation> = Parameters<MutateOf<THook>>[0];

type MutationHook<TData, TVariables> = (options: {
  mutation: UseMutationOptions<TData, ApiError, TVariables>;
}) => UseMutationResult<TData, ApiError, TVariables>;

interface ApiMutationOptions<TData> {
  /** Toast shown on success. */
  successMessage?: string | ((data: TData) => string);
  onSuccess?: (data: TData) => void;
  /** Return true if the form showed the error, e.g. `(e) => applyFieldErrors(form, e)`. */
  onError?: (error: ApiError) => boolean;
  /** Mutations with the same name run one at a time, so the last choice is the one saved. */
  inOrder?: string;
  /** The request ends the session, e.g. deleting the account: go to sign-in, not refresh. */
  endsSession?: boolean;
}

/**
 * Wrap a generated mutation hook: toasts, field errors, and fresh data afterwards.
 * `const save = useApiMutation(useTransactionsCreate, { successMessage: 'Transaction saved' })`
 */
export function useApiMutation<THook extends GeneratedMutation>(
  useGeneratedMutation: THook,
  {
    successMessage,
    onSuccess,
    onError,
    inOrder,
    endsSession,
  }: ApiMutationOptions<MutationData<THook>> = {},
): UseMutationResult<MutationData<THook>, ApiError, MutationVariables<THook>> {
  // The same hook with its types spelled out. TypeScript cannot infer them from the original,
  // which is generic itself.
  const useMutation = useGeneratedMutation as unknown as MutationHook<
    MutationData<THook>,
    MutationVariables<THook>
  >;
  const refreshAll = useRefreshAll();
  const leaveApp = useLeaveApp();

  return useMutation({
    mutation: {
      ...(inOrder !== undefined && { scope: { id: inOrder } }),
      onSuccess: async (data) => {
        if (successMessage !== undefined) {
          const title = typeof successMessage === 'string' ? successMessage : successMessage(data);
          showToast({ variant: 'success', title, outlivesSession: endsSession === true });
        }
        onSuccess?.(data);
        if (endsSession) leaveApp();
        else await refreshAll();
      },
      onError: (error) => {
        if (error.code === 'UNAUTHENTICATED') {
          leaveApp();
          return;
        }
        if (!onError?.(error)) showToast({ variant: 'error', title: error.message });
      },
    },
  });
}
