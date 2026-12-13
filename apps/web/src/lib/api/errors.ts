import type { FieldPath, FieldValues, UseFormReturn } from 'react-hook-form';

import type { ErrorBody, ErrorCode, ErrorEnvelope } from '@/api';

/** For failures where no API message exists: offline, or refused by the proxy. */
const FALLBACK_MESSAGE = 'Something went wrong. Please try again.';

/** Any failed API call. `message` is written by the API and safe to show. */
export class ApiError extends Error {
  readonly status: number;
  readonly code: ErrorCode | 'NETWORK';
  readonly fieldErrors: Readonly<Record<string, string>>;
  readonly requestId: string | null;

  constructor(status: number, body?: ErrorBody, options?: ErrorOptions) {
    super(body?.message ?? FALLBACK_MESSAGE, options);
    this.name = 'ApiError';
    this.status = status;
    this.code = body?.code ?? (status === 0 ? 'NETWORK' : 'INTERNAL');
    this.fieldErrors = body?.field_errors ?? {};
    this.requestId = body?.request_id ?? null;
  }
}

export function isErrorEnvelope(body: unknown): body is ErrorEnvelope {
  if (typeof body !== 'object' || body === null || !('error' in body)) return false;
  const { error } = body;
  return typeof error === 'object' && error !== null && 'code' in error && 'message' in error;
}

/**
 * Show the API's field errors on a form and focus the first one.
 * Returns false if none belong to a field the form has, so the caller can show a toast instead.
 */
export function applyFieldErrors<T extends FieldValues>(
  form: Pick<UseFormReturn<T>, 'getValues' | 'setError'>,
  error: ApiError,
): boolean {
  const fields = Object.keys(form.getValues());
  const matching = Object.entries(error.fieldErrors).filter(([name]) => fields.includes(name));
  matching.forEach(([name, message], index) => {
    form.setError(name as FieldPath<T>, { type: 'server', message }, { shouldFocus: index === 0 });
  });
  return matching.length > 0;
}
