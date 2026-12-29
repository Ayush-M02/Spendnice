'use client';

import { Check } from 'lucide-react';
import { usePathname, useRouter } from 'next/navigation';
import { useEffect, useState } from 'react';
import { useForm } from 'react-hook-form';

import type { TransactionSaved } from '@/api';
import { PaymentMethod, useTransactionsCreate } from '@/api';
import { Banner } from '@/components/ui/Banner';
import { Button } from '@/components/ui/Button';
import { announceSaveAlerts } from '@/features/alerts';
import { formResolver } from '@/lib/api/form';
import { useFormMutation } from '@/lib/api/formMutation';
import { formatDate, formatINR } from '@/lib/format';
import { showToast } from '@/lib/toast';

import type { EntryData } from './EntryData';
import { closeAddTransaction } from './opener';
import type { TransactionValues } from './TransactionFields';
import { newTransaction, TransactionFields, transactionForm } from './TransactionFields';

const TYPES = ['expense', 'income'] as const;

export interface ManualEntryFormProps extends EntryData {
  /** Offers Undo for a saved transaction. It outlives this form, as the toast does. */
  onUndo: (transactionId: string) => void;
}

/** Add one income or expense (PRODUCT_SPEC.md §5.1), then show Wallet View. Receipts are added by editing. */
export function ManualEntryForm({ categories, today, earliestDate, onUndo }: ManualEntryFormProps) {
  const blank: TransactionValues = {
    type: 'expense',
    amount: '',
    category_id: '',
    date: today,
    payment_method: PaymentMethod.upi,
    other_name: '',
  };
  const form = useForm({ resolver: formResolver(transactionForm), defaultValues: blank });
  const router = useRouter();
  const pathname = usePathname();

  const [timesCleared, setTimesCleared] = useState(0);

  // On the hook, not the call, so the toast and Undo still happen if the dialog is closed
  // while saving.
  const create = useFormMutation(useTransactionsCreate, form, {
    onSuccess: (saved) => afterSave(saved),
  });

  // After Clear, ready to start again. In an effect, once the fields are back.
  useEffect(() => {
    if (timesCleared > 0) form.setFocus('amount');
  }, [timesCleared, form]);

  const startOver = () => {
    form.reset(blank);
    setTimesCleared((count) => count + 1);
  };

  const announce = (saved: TransactionSaved) => {
    const category = categories.find(({ id }) => id === saved.category_id);
    const amount = formatINR(saved.amount_paise, {
      sign: saved.type === 'income' ? 'income' : 'expense',
    });
    const name = saved.other_name ?? category?.name;
    const parts = ['Transaction saved', amount, name, formatDate(saved.date)];
    showToast({
      variant: 'success',
      title: parts.filter(Boolean).join(' · '),
      action: { label: 'Undo', onClick: () => onUndo(saved.id) },
    });
  };

  const save = (typed: TransactionValues) => {
    create.send({ data: newTransaction(typed, categories) });
  };

  const afterSave = (saved: TransactionSaved) => {
    announce(saved);
    announceSaveAlerts(saved, () => router.push('/budget'));
    // Done: the dialog closes on Wallet View, where the new figures show.
    closeAddTransaction();
    if (pathname !== '/wallet') router.push('/wallet');
  };

  return (
    <form
      noValidate
      className="grid gap-4 md:grid-cols-2"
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
      <div className="flex flex-wrap items-center justify-end gap-3 pt-2 md:col-span-2">
        <Button type="reset" variant="ghost">
          Clear
        </Button>
        <Button
          type="submit"
          loading={create.isPending}
          icon={<Check aria-hidden className="size-4" />}
        >
          Save transaction
        </Button>
      </div>
    </form>
  );
}
