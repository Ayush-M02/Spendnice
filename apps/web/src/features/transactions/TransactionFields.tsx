'use client';

import { ArrowLeftRight, TrendingDown, TrendingUp } from 'lucide-react';
import type { ReactNode } from 'react';
import type { UseFormReturn } from 'react-hook-form';
import { useWatch } from 'react-hook-form';
import { z } from 'zod';

import type { CategoryDetails, TransactionCreate, TransactionType } from '@/api';
import { PaymentMethod, schemas } from '@/api';
import { CategoryIcon } from '@/components/category/CategoryIcon';
import { Field } from '@/components/ui/Field';
import { Segmented } from '@/components/ui/Segmented';
import { Select, SelectField } from '@/components/ui/Select';
import { TextField } from '@/components/ui/TextField';
import { formatFileSize } from '@/lib/format';

import { PAYMENT_METHOD_LABELS, TYPE_LABELS } from './labels';

const create = schemas.TransactionsCreateBody.shape;
const update = schemas.TransactionsUpdateBody.shape;

/**
 * One transaction's fields, for adding and for editing, checked by the generated schemas.
 * Their category may be empty, which the API refuses; checking it here shows every problem at
 * once. The payment method always holds one, even for income, which never sends it.
 */
export const transactionForm = z.object({
  type: update.type.unwrap(),
  amount: create.amount,
  category_id: create.category_id.min(1),
  date: create.date,
  payment_method: update.payment_method.unwrap(),
  other_name: z.string().max(schemas.transactionsCreateBodyOtherNameOneMax),
});
export type TransactionValues = z.infer<typeof transactionForm>;

/** Whether a field applies to what is chosen: income has no payment method, and only Others take a name. */
export function fieldApplies(
  field: 'payment_method' | 'other_name',
  values: Pick<TransactionValues, 'type' | 'category_id'>,
  categories: readonly CategoryDetails[],
): boolean {
  if (field === 'payment_method') return values.type !== 'income';
  return categories.some(({ id, takes_name }) => id === values.category_id && takes_name);
}

/** The fields to send for a new transaction, leaving out those that don't apply. */
export function newTransaction(
  typed: TransactionValues,
  categories: readonly CategoryDetails[],
): TransactionCreate {
  const { payment_method, other_name, ...rest } = typed;
  return {
    ...rest,
    // Only Expense and Income are offered for a new one.
    type: typed.type === 'income' ? 'income' : 'expense',
    ...(fieldApplies('payment_method', typed, categories) && { payment_method }),
    ...(fieldApplies('other_name', typed, categories) && other_name && { other_name }),
  };
}

const TYPE_ICONS: Record<TransactionType, ReactNode> = {
  expense: <TrendingDown aria-hidden className="size-4" />,
  income: <TrendingUp aria-hidden className="size-4" />,
  transfer: <ArrowLeftRight aria-hidden className="size-4" />,
};

interface TransactionFieldsProps {
  form: UseFormReturn<TransactionValues>;
  categories: readonly CategoryDetails[];
  /** Adding offers Expense and Income; editing also Transfer. */
  types: readonly TransactionType[];
  today: string;
  earliestDate: string;
}

/**
 * Type, then amount, category, its name for Others, payment method (not for income) and date,
 * in two columns (one on phones).
 */
export function TransactionFields({
  form,
  categories,
  types,
  today,
  earliestDate,
}: TransactionFieldsProps) {
  const type = useWatch({ control: form.control, name: 'type' });
  const categoryId = useWatch({ control: form.control, name: 'category_id' });

  const choices = categories.filter((category) => category.type === type);
  const chosen = choices.find((category) => category.id === categoryId);

  const chooseType = (next: TransactionType) => {
    if (next === type) return;
    form.setValue('type', next, { shouldDirty: true });
    // Categories belong to one type, so the old choice no longer fits.
    form.setValue('category_id', '', { shouldDirty: true });
  };
  const values = { type, category_id: categoryId };

  const { errors } = form.formState;
  return (
    <>
      <div className="md:col-span-2">
        <Segmented
          label="Transaction type"
          value={type}
          options={types.map((value) => ({
            value,
            label: TYPE_LABELS[value],
            icon: TYPE_ICONS[value],
          }))}
          onChange={chooseType}
        />
      </div>
      <TextField
        label="Amount"
        inputMode="decimal"
        autoComplete="off"
        placeholder="0"
        startText="₹"
        error={errors.amount?.message}
        {...form.register('amount')}
      />
      <Field label="Category" error={errors.category_id?.message}>
        {(control) => (
          <div className="relative">
            {chosen && (
              <span className="pointer-events-none absolute inset-y-0 left-2 z-10 flex items-center">
                <CategoryIcon category={chosen} size="sm" />
              </span>
            )}
            <Select
              {...control}
              className={chosen ? '[&>select]:pl-11' : ''}
              {...form.register('category_id')}
            >
              <option value="">Choose a category</option>
              {choices.map((category) => (
                <option key={category.id} value={category.id}>
                  {category.name}
                </option>
              ))}
            </Select>
          </div>
        )}
      </Field>
      {fieldApplies('other_name', values, categories) && (
        <TextField
          label="Category name"
          hint="Shown in place of the category, e.g. Birthday gift"
          autoComplete="off"
          maxLength={schemas.transactionsCreateBodyOtherNameOneMax}
          error={errors.other_name?.message}
          {...form.register('other_name')}
        />
      )}
      {fieldApplies('payment_method', values, categories) && (
        <SelectField label="Payment method" {...form.register('payment_method')}>
          {Object.values(PaymentMethod).map((method) => (
            <option key={method} value={method}>
              {PAYMENT_METHOD_LABELS[method]}
            </option>
          ))}
        </SelectField>
      )}
      <TextField
        label="Date"
        type="date"
        min={earliestDate}
        max={today}
        error={errors.date?.message}
        {...form.register('date')}
      />
    </>
  );
}

/** What the file chooser offers. The API judges the file by its bytes. */
export const RECEIPT_TYPES =
  'image/jpeg,image/png,image/webp,image/heic,image/heif,.heic,.heif,application/pdf';

/** Why a receipt can't be sent, before sending it. The API checks the rest. */
export function receiptProblem(file: File, maxBytes: number): string | undefined {
  return file.size > maxBytes ? `File is larger than ${formatFileSize(maxBytes)}.` : undefined;
}
