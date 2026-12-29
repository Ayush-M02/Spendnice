import { zodResolver } from '@hookform/resolvers/zod';
import type { FieldValues, Resolver } from 'react-hook-form';
import type { z } from 'zod';

import { FieldMessage } from '@/api';

type Issue = z.core.$ZodRawIssue;

const savingsAmount = (issue: Issue) =>
  issue.code === 'too_small' ? FieldMessage.AMOUNT_MISSING : FieldMessage.AMOUNT_INVALID;

const newPassword = (issue: Issue) =>
  issue.code === 'too_big' ? FieldMessage.PASSWORD_TOO_LONG : FieldMessage.PASSWORD_TOO_SHORT;

/** Which of the API's messages explains a failed rule, by field. Zod's own text is for developers. */
const MESSAGES: Record<string, (issue: Issue) => FieldMessage> = {
  email: () => FieldMessage.EMAIL_INVALID,
  new_email: () => FieldMessage.EMAIL_INVALID,
  full_name: (issue) =>
    issue.code === 'too_big' ? FieldMessage.NAME_TOO_LONG : FieldMessage.NAME_MISSING,
  phone: () => FieldMessage.PHONE_INVALID,
  city: () => FieldMessage.CITY_TOO_LONG,
  // Signing in only needs some password. New ones have a longer minimum.
  password: (issue) =>
    issue.code === 'too_small' && issue.minimum === 1
      ? FieldMessage.PASSWORD_MISSING
      : newPassword(issue),
  current_password: () => FieldMessage.PASSWORD_MISSING,
  new_password: newPassword,
  // Deleting the account. Password forms that repeat the new password set their own message.
  confirmation: () => FieldMessage.DELETE_NOT_CONFIRMED,
  // Transactions. The API checks the rest, such as a date in the future.
  amount: (issue) =>
    issue.code === 'too_small' ? FieldMessage.AMOUNT_MISSING : FieldMessage.AMOUNT_INVALID,
  category_id: () => FieldMessage.CATEGORY_MISSING,
  other_name: () => FieldMessage.OTHER_NAME_TOO_LONG,
  date: () => FieldMessage.DATE_MISSING,
  // Budgets. Amounts share the transaction rules above.
  start_date: () => FieldMessage.DATE_MISSING,
  // Emergency fund. The API checks the amounts themselves.
  essentials: savingsAmount,
  current_savings: savingsAmount,
  monthly_contribution: savingsAmount,
};

/** Validate a form with a generated schema: `useForm({ resolver: formResolver(schemas.X) })`. */
export function formResolver<TInput extends FieldValues, TOutput>(
  schema: z.ZodType<TOutput, TInput>,
): Resolver<TInput, unknown, TOutput> {
  return zodResolver(schema, {
    error: (issue) => MESSAGES[String(issue.path?.at(-1))]?.(issue),
  });
}
