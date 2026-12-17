'use client';

import { useState } from 'react';
import type { FieldValues, UseFormReturn } from 'react-hook-form';

import type { ApiError } from '@/lib/api/errors';
import { applyFieldErrors } from '@/lib/api/errors';
import type { GeneratedMutation, MutationVariables } from '@/lib/api/mutation';
import { useApiMutation } from '@/lib/api/mutation';

interface AuthMutationOptions {
  onSuccess: () => void;
  /** Return true if the page dealt with the error itself. */
  onError?: (error: ApiError) => boolean;
}

/** Send an auth form. An error that belongs to no field comes back as `problem`, for a banner. */
export function useAuthMutation<
  THook extends GeneratedMutation,
  TForm extends FieldValues,
  TOutput,
>(
  useGeneratedMutation: THook,
  form: UseFormReturn<TForm, unknown, TOutput>,
  { onSuccess, onError }: AuthMutationOptions,
) {
  const [problem, setProblem] = useState<ApiError | null>(null);
  const mutation = useApiMutation(useGeneratedMutation, {
    onSuccess,
    onError: (error) => {
      if (!onError?.(error) && !applyFieldErrors(form, error)) setProblem(error);
      return true;
    },
  });
  return {
    problem,
    isPending: mutation.isPending,
    send: (variables: MutationVariables<THook>) => {
      setProblem(null);
      mutation.mutate(variables);
    },
  };
}
