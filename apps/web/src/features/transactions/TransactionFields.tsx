'use client';

import { ArrowLeftRight, Paperclip, TrendingDown, TrendingUp } from 'lucide-react';
import type { ReactNode, RefObject } from 'react';
import { useId } from 'react';
import type { UseFormReturn } from 'react-hook-form';
import { useWatch } from 'react-hook-form';
import { z } from 'zod';

import type { CategoryDetails, TransactionType } from '@/api';
import { PaymentMethod, schemas, useTransactionsSuggestions } from '@/api';
import { CategoryIcon } from '@/components/category/CategoryIcon';
import { controlClass, Field } from '@/components/ui/Field';
import { Segmented } from '@/components/ui/Segmented';
import { Select, SelectField } from '@/components/ui/Select';
import { TextField } from '@/components/ui/TextField';
import { formatFileSize } from '@/lib/format';
import { useDebounced } from '@/lib/useDebounced';

import { PAYMENT_METHOD_LABELS, TYPE_LABELS } from './labels';

const create = schemas.TransactionsCreateBody.shape;
const update = schemas.TransactionsUpdateBody.shape;

/**
 * One transaction's fields, for adding and for editing, checked by the generated schemas.
 * Their category may be empty, which the API refuses; checking it here shows every problem at
 * once.
 */
export const transactionForm = z.object({
  type: update.type.unwrap(),
  amount: create.amount,
  category_id: create.category_id.min(1),
  date: create.date,
  description: create.description,
  payment_method: update.payment_method.unwrap(),
});
export type TransactionValues = z.infer<typeof transactionForm>;

const TYPE_ICONS: Record<TransactionType, ReactNode> = {
  expense: <TrendingDown aria-hidden className="size-4" />,
  income: <TrendingUp aria-hidden className="size-4" />,
  transfer: <ArrowLeftRight aria-hidden className="size-4" />,
};

const SUGGEST_AFTER_MS = 250;

interface TransactionFieldsProps {
  form: UseFormReturn<TransactionValues>;
  categories: readonly CategoryDetails[];
  /** Adding offers Expense and Income; editing also Transfer. */
  types: readonly TransactionType[];
  today: string;
  earliestDate: string;
}

/** Type, amount, category, description, payment method and date, laid out in two columns. */
export function TransactionFields({
  form,
  categories,
  types,
  today,
  earliestDate,
}: TransactionFieldsProps) {
  const suggestionsId = useId();
  const type = useWatch({ control: form.control, name: 'type' });
  const categoryId = useWatch({ control: form.control, name: 'category_id' });
  const description = useWatch({ control: form.control, name: 'description' });

  // Suggestions are for what people buy and are paid; transfers have none.
  const term = useDebounced(description.trim().slice(0, 100), SUGGEST_AFTER_MS);
  const suggestions = useTransactionsSuggestions(
    { q: term, type: type === 'income' ? 'income' : 'expense' },
    { query: { enabled: term.length > 0 && type !== 'transfer', staleTime: 60_000 } },
  );

  const choices = categories.filter((category) => category.type === type);
  const chosen = choices.find((category) => category.id === categoryId);

  const chooseType = (next: TransactionType) => {
    if (next === type) return;
    form.setValue('type', next, { shouldDirty: true });
    // Categories belong to one type, so the old choice no longer fits.
    form.setValue('category_id', '', { shouldDirty: true });
  };

  const describe = (text: string) => {
    // A known merchant picked from the list suggests its category, unless one was chosen.
    const match = suggestions.data?.find((suggestion) => suggestion.description === text);
    if (!match || form.getFieldState('category_id').isDirty) return;
    if (choices.some((category) => category.id === match.category_id)) {
      form.setValue('category_id', match.category_id, { shouldValidate: true });
    }
  };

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
      <div className="md:col-span-2">
        <TextField
          label="Amount"
          inputMode="decimal"
          autoComplete="off"
          placeholder="0"
          startText="₹"
          error={errors.amount?.message}
          {...form.register('amount')}
        />
      </div>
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
      <TextField
        label={type === 'income' ? 'Description or payer' : 'Description or merchant'}
        placeholder={type === 'income' ? 'e.g. Salary credit' : 'e.g. Swiggy, Uber'}
        autoComplete="off"
        list={suggestionsId}
        error={errors.description?.message}
        {...form.register('description', { onChange: (event) => describe(event.target.value) })}
      />
      <datalist id={suggestionsId}>
        {suggestions.data?.map((suggestion) => (
          <option key={suggestion.description} value={suggestion.description} />
        ))}
      </datalist>
      <SelectField label="Payment method" {...form.register('payment_method')}>
        {Object.values(PaymentMethod).map((method) => (
          <option key={method} value={method}>
            {PAYMENT_METHOD_LABELS[method]}
          </option>
        ))}
      </SelectField>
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

interface ReceiptInputProps {
  label: string;
  hint: string;
  error: string | undefined;
  inputRef: RefObject<HTMLInputElement | null>;
  onChoose: (file: File | undefined) => void;
}

/** Choose a photo or PDF of a receipt or bill. */
export function ReceiptInput({ label, hint, error, inputRef, onChoose }: ReceiptInputProps) {
  return (
    <Field label={label} error={error} hint={<p className="text-small text-ink-3">{hint}</p>}>
      {(control) => (
        <div className="relative">
          <Paperclip
            aria-hidden
            className="pointer-events-none absolute inset-y-0 left-4 my-auto size-4 text-ink-3"
          />
          <input
            {...control}
            ref={inputRef}
            type="file"
            accept={RECEIPT_TYPES}
            className={`${controlClass} cursor-pointer py-3 pl-11 text-small file:mr-3 file:border-0 file:bg-transparent file:font-medium file:text-brand`}
            onChange={(event) => onChoose(event.target.files?.[0])}
          />
        </div>
      )}
    </Field>
  );
}
