import { zodResolver } from '@hookform/resolvers/zod';
import type { FieldValues, Resolver } from 'react-hook-form';
import type { z } from 'zod';

import { FieldMessage } from '@/api';

type Issue = z.core.$ZodRawIssue;

/** Which of the API's messages explains a failed rule, by field. Zod's own text is for developers. */
const MESSAGES: Record<string, (issue: Issue) => FieldMessage> = {
  email: () => FieldMessage.EMAIL_INVALID,
  full_name: (issue) =>
    issue.code === 'too_big' ? FieldMessage.NAME_TOO_LONG : FieldMessage.NAME_MISSING,
  password: (issue) => {
    if (issue.code === 'too_big') return FieldMessage.PASSWORD_TOO_LONG;
    // Signing in only needs some password. New ones have a longer minimum.
    const isNew = issue.code === 'too_small' && issue.minimum !== 1;
    return isNew ? FieldMessage.PASSWORD_TOO_SHORT : FieldMessage.PASSWORD_MISSING;
  },
};

/** Validate a form with a generated schema: `useForm({ resolver: formResolver(schemas.X) })`. */
export function formResolver<TInput extends FieldValues, TOutput>(
  schema: z.ZodType<TOutput, TInput>,
): Resolver<TInput, unknown, TOutput> {
  return zodResolver(schema, {
    error: (issue) => MESSAGES[String(issue.path?.at(-1))]?.(issue),
  });
}
