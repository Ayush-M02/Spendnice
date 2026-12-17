'use client';

import { useState } from 'react';
import type { FieldValues, UseFormReturn } from 'react-hook-form';

import type { ApiError } from './errors';
import { applyFieldErrors } from './errors';
import type { GeneratedMutation, MutationData, MutationVariables } from './mutation';
import { useApiMutation } from './mutation';

interface FormMutationOptions<TData> {
  successMessage?: string;
  onSuccess: (data: TData) => void;
  /** Return true if the page dealt with the error itself. */
  onError?: (error: ApiError) => boolean;
}

/** Send a form. An error that belongs to no field comes back as `problem`, for a banner. */
export function useFormMutation<
  THook extends GeneratedMutation,
  TForm extends FieldValues,
  TOutput,
>(
  useGeneratedMutation: THook,
  form: UseFormReturn<TForm, unknown, TOutput>,
  { successMessage, onSuccess, onError }: FormMutationOptions<MutationData<THook>>,
) {
  const [problem, setProblem] = useState<ApiError | null>(null);
  const mutation = useApiMutation(useGeneratedMutation, {
    ...(successMessage && { successMessage }),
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
