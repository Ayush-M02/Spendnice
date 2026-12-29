'use client';

import { ExternalLink, Paperclip } from 'lucide-react';
import { useRouter } from 'next/navigation';
import { useRef } from 'react';
import { useForm } from 'react-hook-form';

import type { TransactionDetails, TransactionUpdate } from '@/api';
import {
  PaymentMethod,
  useTransactionsAttachReceipt,
  useTransactionsRemoveReceipt,
  useTransactionsUpdate,
} from '@/api';
import { Banner } from '@/components/ui/Banner';
import { Button, ButtonAnchor } from '@/components/ui/Button';
import { Dialog } from '@/components/ui/Dialog';
import { announceSaveAlerts } from '@/features/alerts';
import { formResolver } from '@/lib/api/form';
import { useFormMutation } from '@/lib/api/formMutation';
import { useApiMutation } from '@/lib/api/mutation';
import { formatAmountInput, formatFileSize } from '@/lib/format';
import { showToast } from '@/lib/toast';

import type { EntryData } from './EntryData';
import { WithEntryData } from './EntryData';
import type { TransactionValues } from './TransactionFields';
import {
  fieldApplies,
  RECEIPT_TYPES,
  receiptProblem,
  TransactionFields,
  transactionForm,
} from './TransactionFields';

const TYPES = ['expense', 'income', 'transfer'] as const;
const FIELDS = [
  'type',
  'amount',
  'category_id',
  'date',
  'payment_method',
  'other_name',
] as const satisfies readonly (keyof TransactionValues)[];

interface EditTransactionDialogProps {
  /** The transaction to edit; none closes the dialog. */
  transaction: TransactionDetails | null;
  onClose: () => void;
  returnFocusTo: () => HTMLElement | null;
}

export function EditTransactionDialog({
  transaction,
  onClose,
  returnFocusTo,
}: EditTransactionDialogProps) {
  return (
    <Dialog
      title="Edit transaction"
      width="wide"
      open={transaction !== null}
      onOpenChange={(open) => {
        if (!open) onClose();
      }}
      returnFocusTo={returnFocusTo}
    >
      {transaction && (
        <WithEntryData>
          {(data) => (
            <>
              {/* Keyed, so that a different transaction starts a fresh form. */}
              <EditForm
                key={transaction.id}
                transaction={transaction}
                onClose={onClose}
                {...data}
              />
              <ReceiptActions transaction={transaction} maxBytes={data.maxReceiptBytes} />
            </>
          )}
        </WithEntryData>
      )}
    </Dialog>
  );
}

interface EditFormProps extends EntryData {
  transaction: TransactionDetails;
  onClose: () => void;
}

/** The transaction's fields, sending only what changed. Transfer can be chosen here. */
function EditForm({ transaction, onClose, categories, today, earliestDate }: EditFormProps) {
  const form = useForm({
    resolver: formResolver(transactionForm),
    defaultValues: {
      type: transaction.type,
      amount: formatAmountInput(transaction.amount_paise),
      category_id: transaction.category_id,
      date: transaction.date,
      // Income has none; this is what it gets if it becomes an expense.
      payment_method: transaction.payment_method ?? PaymentMethod.upi,
      other_name: transaction.other_name ?? '',
    },
  });
  const router = useRouter();
  const update = useFormMutation(useTransactionsUpdate, form, {
    successMessage: 'Transaction updated',
    onSuccess: (saved) => {
      onClose();
      announceSaveAlerts(saved, () => router.push('/budget'));
    },
  });

  // Read while rendering, which is when the form starts tracking it.
  const { dirtyFields } = form.formState;
  const save = (typed: TransactionValues) => {
    // Only what changed, so an edit made elsewhere in the meantime is not undone.
    const changed = FIELDS.filter((field) => {
      if (field === 'payment_method') {
        // Income sends none. Leaving income, the expense needs one, even if left as it was.
        if (!fieldApplies(field, typed, categories)) return false;
        return dirtyFields[field] || (dirtyFields.type && transaction.type === 'income');
      }
      // A category without names drops the name on its own.
      if (field === 'other_name' && !fieldApplies(field, typed, categories)) return false;
      return dirtyFields[field];
    });
    if (changed.length === 0) {
      onClose();
      return;
    }
    const changes = Object.fromEntries(
      changed.map((field) => [field, typed[field]]),
    ) as TransactionUpdate;
    update.send({ transactionId: transaction.id, data: changes });
  };

  return (
    <form
      noValidate
      className="grid gap-4 md:grid-cols-2"
      onSubmit={(event) => void form.handleSubmit(save)(event)}
    >
      {update.problem && (
        <div className="md:col-span-2">
          <Banner variant="error">{update.problem.message}</Banner>
        </div>
      )}
      <TransactionFields
        form={form}
        categories={categories}
        types={TYPES}
        // An older date stays allowed; a new one can't be in the future.
        today={today}
        earliestDate={earliestDate}
      />
      <div className="flex flex-wrap gap-3 md:col-span-2">
        <Button type="submit" loading={update.isPending}>
          Save changes
        </Button>
        <Button variant="secondary" onClick={onClose}>
          Cancel
        </Button>
      </div>
    </form>
  );
}

interface ReceiptActionsProps {
  transaction: TransactionDetails;
  maxBytes: number;
}

/** View, add, replace or remove the receipt. Each takes effect at once, apart from the form. */
function ReceiptActions({ transaction, maxBytes }: ReceiptActionsProps) {
  const input = useRef<HTMLInputElement>(null);
  const { attachment } = transaction;
  const attach = useApiMutation(useTransactionsAttachReceipt, {
    successMessage: attachment ? 'Receipt replaced' : 'Receipt added',
  });
  const remove = useApiMutation(useTransactionsRemoveReceipt, {
    successMessage: 'Receipt removed',
  });

  const choose = (file: File | undefined) => {
    if (!file) return;
    const problem = receiptProblem(file, maxBytes);
    if (problem) showToast({ variant: 'error', title: problem });
    else attach.mutate({ transactionId: transaction.id, data: file });
  };

  return (
    <section
      aria-label="Receipt"
      className="flex flex-wrap items-center gap-3 border-t border-line pt-4"
    >
      <Paperclip aria-hidden className="size-4 text-ink-3" />
      <p className="grow text-ink-2">
        {attachment
          ? `Receipt attached (${attachment.mime_type === 'application/pdf' ? 'PDF' : 'photo'})`
          : `No receipt. Add a photo or PDF, up to ${formatFileSize(maxBytes)}.`}
      </p>
      <input
        ref={input}
        type="file"
        hidden
        aria-label="Receipt or bill"
        accept={RECEIPT_TYPES}
        onChange={(event) => {
          choose(event.target.files?.[0]);
          // Choosing the same file again should still upload it.
          event.target.value = '';
        }}
      />
      {attachment && (
        // A plain link: the API answers with a redirect to the file's own address.
        <ButtonAnchor
          href={attachment.url}
          target="_blank"
          rel="noopener noreferrer"
          variant="secondary"
          size="sm"
        >
          <ExternalLink aria-hidden className="size-4" />
          View receipt
        </ButtonAnchor>
      )}
      <Button
        variant="secondary"
        size="sm"
        loading={attach.isPending}
        onClick={() => input.current?.click()}
      >
        {attachment ? 'Replace' : 'Add receipt'}
      </Button>
      {attachment && (
        <Button
          variant="ghost"
          size="sm"
          loading={remove.isPending}
          onClick={() => remove.mutate({ transactionId: transaction.id })}
        >
          Remove
        </Button>
      )}
    </section>
  );
}
