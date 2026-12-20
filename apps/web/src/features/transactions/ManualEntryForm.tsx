'use client';

import { Check, Paperclip, TrendingDown, TrendingUp } from 'lucide-react';
import type { ReactNode } from 'react';
import { useEffect, useRef, useState } from 'react';
import { useForm, useWatch } from 'react-hook-form';
import type { z } from 'zod';

import type { CategoryDetails, ManualType, TransactionDetails } from '@/api';
import {
  PaymentMethod,
  schemas,
  useTransactionsAttachReceipt,
  useTransactionsCreate,
  useTransactionsSuggestions,
} from '@/api';
import { CategoryIcon } from '@/components/category/CategoryIcon';
import { Banner } from '@/components/ui/Banner';
import { Button } from '@/components/ui/Button';
import { controlClass, Field } from '@/components/ui/Field';
import { Segmented } from '@/components/ui/Segmented';
import { Select, SelectField } from '@/components/ui/Select';
import { TextField } from '@/components/ui/TextField';
import { formResolver } from '@/lib/api/form';
import { useFormMutation } from '@/lib/api/formMutation';
import { useApiMutation } from '@/lib/api/mutation';
import { formatDate, formatFileSize, formatINR } from '@/lib/format';
import { showToast } from '@/lib/toast';
import { useDebounced } from '@/lib/useDebounced';

import { PAYMENT_METHOD_LABELS } from './labels';

// The generated schema allows an empty category, which the API then refuses. Catching it here
// shows every problem at once.
const entryForm = schemas.TransactionsCreateBody.extend({
  category_id: schemas.TransactionsCreateBody.shape.category_id.min(1),
});
type EntryValues = z.input<typeof entryForm>;
type Entry = z.output<typeof entryForm>;

const TYPES = [
  { value: 'expense', label: 'Expense', icon: <TrendingDown aria-hidden className="size-4" /> },
  { value: 'income', label: 'Income', icon: <TrendingUp aria-hidden className="size-4" /> },
] as const satisfies readonly { value: ManualType; label: string; icon: ReactNode }[];

const SUGGEST_AFTER_MS = 250;

export interface ManualEntryFormProps {
  categories: readonly CategoryDetails[];
  today: string;
  earliestDate: string;
  maxReceiptBytes: number;
  /** Offers Undo for a saved transaction. It outlives this form, as the toast does. */
  onUndo: (transactionId: string) => void;
}

/** Add one income or expense (PRODUCT_SPEC.md §5.1), and then the next. */
export function ManualEntryForm({
  categories,
  today,
  earliestDate,
  maxReceiptBytes,
  onUndo,
}: ManualEntryFormProps) {
  const blank: EntryValues = {
    type: 'expense',
    amount: '',
    category_id: '',
    date: today,
    description: '',
    payment_method: PaymentMethod.upi,
  };
  const form = useForm({ resolver: formResolver(entryForm), defaultValues: blank });
  const type = useWatch({ control: form.control, name: 'type' }) ?? 'expense';
  const categoryId = useWatch({ control: form.control, name: 'category_id' });
  const description = useWatch({ control: form.control, name: 'description' });

  const [receipt, setReceipt] = useState<File | null>(null);
  const [receiptError, setReceiptError] = useState<string>();
  const receiptInput = useRef<HTMLInputElement>(null);
  const [entriesSaved, setEntriesSaved] = useState(0);

  // The receipt chosen when Save was pressed, for after the save.
  const receiptToSend = useRef<File | null>(null);
  // On the hook, not the call, so the toast, Undo and receipt still happen if the dialog is
  // closed while saving.
  const create = useFormMutation(useTransactionsCreate, form, {
    onSuccess: (saved) => afterSave(saved),
  });
  const attach = useApiMutation(useTransactionsAttachReceipt, {
    onError: (error) => {
      showToast({
        variant: 'warning',
        title: `Transaction saved, but the receipt didn't upload. ${error.message}`,
      });
      return true;
    },
  });

  const term = useDebounced(description.trim().slice(0, 100), SUGGEST_AFTER_MS);
  const suggestions = useTransactionsSuggestions(
    { q: term, type },
    { query: { enabled: term.length > 0, staleTime: 60_000 } },
  );

  const choices = categories.filter((category) => category.type === type);
  const chosen = choices.find((category) => category.id === categoryId);

  // After a save or Clear, ready for the next entry. In an effect, once the fields are back.
  useEffect(() => {
    if (entriesSaved > 0) form.setFocus('amount');
  }, [entriesSaved, form]);

  const clearReceipt = () => {
    setReceipt(null);
    setReceiptError(undefined);
    // A file input cannot be controlled, so it is emptied by hand.
    if (receiptInput.current) receiptInput.current.value = '';
  };

  const startOver = (keep: Partial<EntryValues> = {}) => {
    form.reset({ ...blank, ...keep });
    clearReceipt();
    setEntriesSaved((count) => count + 1);
  };

  const announce = (saved: TransactionDetails) => {
    const category = categories.find(({ id }) => id === saved.category_id);
    const amount = formatINR(saved.amount_paise, {
      sign: saved.type === 'income' ? 'income' : 'expense',
    });
    const parts = ['Transaction saved', amount, category?.name, formatDate(saved.date)];
    showToast({
      variant: 'success',
      title: parts.filter(Boolean).join(' · '),
      action: { label: 'Undo', onClick: () => onUndo(saved.id) },
    });
  };

  const chooseType = (next: ManualType) => {
    if (next === type) return;
    form.setValue('type', next);
    // Categories belong to one type, so the old choice no longer fits.
    form.setValue('category_id', '');
  };

  const describe = (text: string) => {
    // A known merchant picked from the list suggests its category, unless one was chosen.
    const match = suggestions.data?.find((suggestion) => suggestion.description === text);
    if (!match || form.getFieldState('category_id').isDirty) return;
    if (choices.some((category) => category.id === match.category_id)) {
      form.setValue('category_id', match.category_id, { shouldValidate: true });
    }
  };

  const chooseReceipt = (file: File | undefined) => {
    setReceiptError(undefined);
    if (file && file.size > maxReceiptBytes) {
      clearReceipt();
      setReceiptError(`File is larger than ${formatFileSize(maxReceiptBytes)}.`);
      return;
    }
    setReceipt(file ?? null);
  };

  const save = (typed: Entry) => {
    receiptToSend.current = receipt;
    create.send({ data: typed });
  };

  const afterSave = (saved: TransactionDetails) => {
    announce(saved);
    // Cleared even if the receipt fails, so saving again cannot add it twice. The type,
    // date and payment method stay, for the next of a few similar entries.
    startOver({
      type: saved.type === 'income' ? 'income' : 'expense',
      date: saved.date,
      payment_method: saved.payment_method,
    });
    const file = receiptToSend.current;
    receiptToSend.current = null;
    if (file) attach.mutate({ transactionId: saved.id, data: file });
  };

  const { errors } = form.formState;
  const isIncome = type === 'income';
  return (
    <form
      noValidate
      className="grid gap-4 md:grid-cols-2"
      // Built when sent, so that the handler can reach the file input.
      onSubmit={(event) => void form.handleSubmit(save)(event)}
      onReset={(event) => {
        event.preventDefault();
        startOver();
      }}
    >
      {create.problem && (
        <div className="md:col-span-2">
          <Banner variant="error">{create.problem.message}</Banner>
        </div>
      )}
      <div className="md:col-span-2">
        <Segmented label="Transaction type" value={type} options={TYPES} onChange={chooseType} />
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
        label={isIncome ? 'Description or payer' : 'Description or merchant'}
        placeholder={isIncome ? 'e.g. Salary credit' : 'e.g. Swiggy, Uber'}
        autoComplete="off"
        list="merchant-suggestions"
        error={errors.description?.message}
        {...form.register('description', { onChange: (event) => describe(event.target.value) })}
      />
      <datalist id="merchant-suggestions">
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
      <Field
        label="Receipt or bill (optional)"
        error={receiptError}
        hint={
          <p className="text-small text-ink-3">
            {receipt
              ? `${receipt.name} · uploads after saving`
              : `Photo or PDF, up to ${formatFileSize(maxReceiptBytes)}.`}
          </p>
        }
      >
        {(control) => (
          <div className="relative">
            <Paperclip
              aria-hidden
              className="pointer-events-none absolute inset-y-0 left-4 my-auto size-4 text-ink-3"
            />
            <input
              {...control}
              ref={receiptInput}
              type="file"
              accept="image/jpeg,image/png,image/webp,image/heic,image/heif,.heic,.heif,application/pdf"
              className={`${controlClass} cursor-pointer py-3 pl-11 text-small file:mr-3 file:border-0 file:bg-transparent file:font-medium file:text-brand`}
              onChange={(event) => chooseReceipt(event.target.files?.[0])}
            />
          </div>
        )}
      </Field>
      <div className="flex flex-wrap items-end gap-3 md:col-span-2">
        <Button
          type="submit"
          loading={create.isPending}
          icon={<Check aria-hidden className="size-4" />}
        >
          Save transaction
        </Button>
        <Button type="reset" variant="ghost">
          Clear
        </Button>
      </div>
    </form>
  );
}
