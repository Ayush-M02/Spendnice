'use client';

import type { RefObject } from 'react';
import { useForm, useWatch } from 'react-hook-form';
import { z } from 'zod';

import type { BudgetPeriod, CategoryDetails, SpendingAverages } from '@/api';
import { schemas, useBudgetsSaveCategory } from '@/api';
import { Banner } from '@/components/ui/Banner';
import { Button } from '@/components/ui/Button';
import { Dialog } from '@/components/ui/Dialog';
import { SelectField } from '@/components/ui/Select';
import { TextField } from '@/components/ui/TextField';
import { formResolver } from '@/lib/api/form';
import { useFormMutation } from '@/lib/api/formMutation';
import { formatAmountInput, formatINR, formatMonthRange } from '@/lib/format';

/** The category goes in the address; the amount is the generated body's. */
const categoryBudgetForm = z.object({
  category_id: z.string().min(1),
  amount: schemas.BudgetsSaveCategoryBody.shape.amount,
});
type CategoryBudgetValues = z.infer<typeof categoryBudgetForm>;

/** Adding offers the categories without a budget; editing changes one category's amount. */
export type CategoryBudgetEdit =
  | { mode: 'add'; choices: readonly CategoryDetails[] }
  | { mode: 'edit'; category: CategoryDetails; amountPaise: number };

interface CategoryBudgetDialogProps {
  editing: CategoryBudgetEdit | null;
  onClose: () => void;
  period: BudgetPeriod;
  averages: SpendingAverages | null;
  returnFocusTo: RefObject<HTMLElement | null> | (() => HTMLElement | null);
}

/** Add category budget, or Edit one (PRODUCT_SPEC.md §6.2). */
export function CategoryBudgetDialog({
  editing,
  onClose,
  period,
  averages,
  returnFocusTo,
}: CategoryBudgetDialogProps) {
  const title =
    editing?.mode === 'edit' ? `Edit ${editing.category.name} budget` : 'Add category budget';
  return (
    <Dialog
      title={title}
      open={editing !== null}
      onOpenChange={(open) => {
        if (!open) onClose();
      }}
      returnFocusTo={returnFocusTo}
    >
      {editing && (
        <CategoryBudgetForm
          editing={editing}
          onDone={onClose}
          period={period}
          averages={averages}
        />
      )}
    </Dialog>
  );
}

interface CategoryBudgetFormProps {
  editing: CategoryBudgetEdit;
  onDone: () => void;
  period: BudgetPeriod;
  averages: SpendingAverages | null;
}

function CategoryBudgetForm({ editing, onDone, period, averages }: CategoryBudgetFormProps) {
  const isNew = editing.mode === 'add';
  const choices = isNew ? editing.choices : [editing.category];
  const form = useForm<CategoryBudgetValues>({
    resolver: formResolver(categoryBudgetForm),
    defaultValues: isNew
      ? { category_id: '', amount: '' }
      : { category_id: editing.category.id, amount: formatAmountInput(editing.amountPaise) },
  });
  const save = useFormMutation(useBudgetsSaveCategory, form, {
    successMessage: isNew ? 'Category budget added' : 'Category budget updated',
    onSuccess: onDone,
  });
  const categoryId = useWatch({ control: form.control, name: 'category_id' });
  const chosen = choices.find(({ id }) => id === categoryId);
  const average = averages?.categories.find(({ category_id }) => category_id === categoryId);
  const { errors } = form.formState;
  return (
    <form
      noValidate
      className="flex flex-col gap-4"
      onSubmit={(event) =>
        void form.handleSubmit(({ category_id, amount }) =>
          save.send({ categoryId: category_id, data: { amount } }),
        )(event)
      }
    >
      {save.problem && <Banner variant="error">{save.problem.message}</Banner>}
      <SelectField
        label="Category"
        disabled={!isNew}
        error={errors.category_id?.message}
        {...form.register('category_id')}
      >
        {isNew && <option value="">Choose a category</option>}
        {choices.map((category) => (
          <option key={category.id} value={category.id}>
            {category.name}
          </option>
        ))}
      </SelectField>
      <TextField
        label={period === 'weekly' ? 'Amount a week' : 'Amount a month'}
        inputMode="decimal"
        autoComplete="off"
        placeholder="e.g. 5,000"
        startText="₹"
        autoFocus={!isNew}
        error={errors.amount?.message}
        {...form.register('amount')}
      />
      {averages && chosen && average && (
        <p className="text-small text-ink-2">
          {average.average_paise === 0
            ? `You spent nothing on ${chosen.name} over ${formatMonthRange(averages.date_from, averages.date_to)}.`
            : `You spent about ${formatINR(average.average_paise)} a month on ${chosen.name} over ${formatMonthRange(averages.date_from, averages.date_to)}.`}
        </p>
      )}
      <div className="flex flex-wrap justify-end gap-3">
        <Button type="button" variant="secondary" onClick={onDone}>
          Cancel
        </Button>
        <Button type="submit" loading={save.isPending}>
          {isNew ? 'Add budget' : 'Save changes'}
        </Button>
      </div>
    </form>
  );
}
