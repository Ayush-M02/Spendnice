'use client';

import { useState } from 'react';
import type { FieldValues, UseFormReturn } from 'react-hook-form';

import type { ApiError } from './errors';
import { applyFieldErrors } from './errors';
import type { GeneratedMutation, MutationData, MutationVariables } from './mutation';
import { useApiMutation } from './mutation';

interface FormMutationOptions<TData> {
  successMessage?: string;
  onSuccess?: (data: TData) => void;
  /** Return true if the page dealt with the error itself. */
  onError?: (error: ApiError) => boolean;
  /** As `useApiMutation`'s: the request ends the session. */
  endsSession?: boolean;
}

/** Send a form. An error that belongs to no field comes back as `problem`, for a banner. */
export function useFormMutation<
  THook extends GeneratedMutation,
  TForm extends FieldValues,
  TOutput,
>(
  useGeneratedMutation: THook,
  form: UseFormReturn<TForm, unknown, TOutput>,
  {
    successMessage,
    onSuccess,
    onError,
    endsSession,
  }: FormMutationOptions<MutationData<THook>> = {},
) {
  const [problem, setProblem] = useState<ApiError | null>(null);
  const mutation = useApiMutation(useGeneratedMutation, {
    ...(successMessage && { successMessage }),
    ...(onSuccess && { onSuccess }),
    ...(endsSession && { endsSession }),
    onError: (error) => {
      if (!onError?.(error) && !applyFieldErrors(form, error)) setProblem(error);
      return true;
    },
  });
  return {
    problem,
    isPending: mutation.isPending,
    /** Stays true after success, e.g. to keep a button busy while the page goes elsewhere. */
    isSuccess: mutation.isSuccess,
    /** `then` runs after this one send succeeds, e.g. to start the next request of a form. */
    send: (variables: MutationVariables<THook>, then?: (data: MutationData<THook>) => void) => {
      setProblem(null);
      if (then) mutation.mutate(variables, { onSuccess: then });
      else mutation.mutate(variables);
    },
  };
}
