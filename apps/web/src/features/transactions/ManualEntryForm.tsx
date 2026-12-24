'use client';

import { Check } from 'lucide-react';
import { useRouter } from 'next/navigation';
import { useEffect, useRef, useState } from 'react';
import { useForm } from 'react-hook-form';

import type { TransactionSaved } from '@/api';
import { PaymentMethod, useTransactionsAttachReceipt, useTransactionsCreate } from '@/api';
import { Banner } from '@/components/ui/Banner';
import { Button } from '@/components/ui/Button';
import { announceSaveAlerts } from '@/features/alerts';
import { formResolver } from '@/lib/api/form';
import { useFormMutation } from '@/lib/api/formMutation';
import { useApiMutation } from '@/lib/api/mutation';
import { formatDate, formatFileSize, formatINR } from '@/lib/format';
import { showToast } from '@/lib/toast';

import type { EntryData } from './EntryData';
import { closeAddTransaction } from './opener';
import type { TransactionValues } from './TransactionFields';
import {
  ReceiptInput,
  receiptProblem,
  TransactionFields,
  transactionForm,
} from './TransactionFields';

const TYPES = ['expense', 'income'] as const;

export interface ManualEntryFormProps extends EntryData {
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
  const blank: TransactionValues = {
    type: 'expense',
    amount: '',
    category_id: '',
    date: today,
    description: '',
    payment_method: PaymentMethod.upi,
  };
  const form = useForm({ resolver: formResolver(transactionForm), defaultValues: blank });
  const router = useRouter();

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

  const startOver = (keep: Partial<TransactionValues> = {}) => {
    form.reset({ ...blank, ...keep });
    clearReceipt();
    setEntriesSaved((count) => count + 1);
  };

  const announce = (saved: TransactionSaved) => {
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

  const chooseReceipt = (file: File | undefined) => {
    const problem = file && receiptProblem(file, maxReceiptBytes);
    if (problem) {
      clearReceipt();
      setReceiptError(problem);
      return;
    }
    setReceiptError(undefined);
    setReceipt(file ?? null);
  };

  const save = (typed: TransactionValues) => {
    receiptToSend.current = receipt;
    // Only Expense and Income are offered here.
    create.send({ data: { ...typed, type: typed.type === 'income' ? 'income' : 'expense' } });
  };

  const afterSave = (saved: TransactionSaved) => {
    announce(saved);
    announceSaveAlerts(saved, () => {
      // The dialog stays open for the next entry; going to Budget closes it.
      closeAddTransaction();
      router.push('/budget');
    });
    // Cleared even if the receipt fails, so saving again cannot add it twice. The type,
    // date and payment method stay, for the next of a few similar entries.
    startOver({ type: saved.type, date: saved.date, payment_method: saved.payment_method });
    const file = receiptToSend.current;
    receiptToSend.current = null;
    if (file) attach.mutate({ transactionId: saved.id, data: file });
  };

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
      <TransactionFields
        form={form}
        categories={categories}
        types={TYPES}
        today={today}
        earliestDate={earliestDate}
      />
      <ReceiptInput
        label="Receipt or bill (optional)"
        hint={
          receipt
            ? `${receipt.name} · uploads after saving`
            : `Photo or PDF, up to ${formatFileSize(maxReceiptBytes)}.`
        }
        error={receiptError}
        inputRef={receiptInput}
        onChoose={chooseReceipt}
      />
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
