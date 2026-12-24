'use client';

import { Check } from 'lucide-react';
import { useForm } from 'react-hook-form';

import type { BudgetSettingsDetails, OverallBudgetUpdate } from '@/api';
import { BudgetPeriod, schemas, useBudgetsSaveOverall } from '@/api';
import { Banner } from '@/components/ui/Banner';
import { Button } from '@/components/ui/Button';
import { SelectField } from '@/components/ui/Select';
import { TextField } from '@/components/ui/TextField';
import { formResolver } from '@/lib/api/form';
import { useFormMutation } from '@/lib/api/formMutation';
import { formatAmountInput } from '@/lib/format';

import { PERIOD_LABELS } from './labels';

interface OverallBudgetFormProps {
  /** The latest save. */
  settings: BudgetSettingsDetails;
  /** The first day of the current month: a first budget's start date. */
  firstDay: string;
  /** The earliest start date the API takes. Later ones plan a budget ahead. */
  earliestDate: string;
}

/** Amount, Period and Start date of the overall budget (PRODUCT_SPEC.md §6.1). */
export function OverallBudgetForm({ settings, firstDay, earliestDate }: OverallBudgetFormProps) {
  const saved = toForm(settings, firstDay);
  // `values` takes in a save made on another device, which arrives with a refresh, and
  // leaves alone a field that is being typed in.
  const form = useForm<OverallBudgetUpdate>({
    resolver: formResolver(schemas.BudgetsSaveOverallBody),
    defaultValues: saved,
    values: saved,
    resetOptions: { keepDirtyValues: true },
  });
  const save = useFormMutation(useBudgetsSaveOverall, form, {
    successMessage: 'Overall budget saved',
    // `resetOptions` applies to every reset; this one replaces what was typed with what was saved.
    onSuccess: (latest) => form.reset(toForm(latest, firstDay), { keepDirtyValues: false }),
  });
  const { errors } = form.formState;
  return (
    <form
      noValidate
      aria-labelledby="overall-form-title"
      className="flex flex-col gap-4"
      onSubmit={(event) => void form.handleSubmit((data) => save.send({ data }))(event)}
    >
      <h2 id="overall-form-title" className="text-section-title">
        Set overall budget
      </h2>
      {save.problem && <Banner variant="error">{save.problem.message}</Banner>}
      <TextField
        label="Amount"
        inputMode="decimal"
        autoComplete="off"
        placeholder="e.g. 40,000"
        startText="₹"
        defaultValue={saved.amount}
        error={errors.amount?.message}
        {...form.register('amount')}
      />
      <div className="grid gap-4 sm:grid-cols-2">
        <SelectField label="Period" defaultValue={saved.period} {...form.register('period')}>
          {Object.values(BudgetPeriod).map((period) => (
            <option key={period} value={period}>
              {PERIOD_LABELS[period]}
            </option>
          ))}
        </SelectField>
        <TextField
          label="Start date"
          type="date"
          min={earliestDate}
          defaultValue={saved.start_date}
          error={errors.start_date?.message}
          {...form.register('start_date')}
        />
      </div>
      <p className="text-small text-ink-2">
        {settings.overall_amount_paise === null
          ? 'Your budget counts from its start date, even if that is in an earlier month.'
          : 'Changes apply from this month. Earlier months keep the budget they had.'}
      </p>
      <div>
        <Button
          type="submit"
          loading={save.isPending}
          icon={<Check aria-hidden className="size-4" />}
        >
          Save budget
        </Button>
      </div>
    </form>
  );
}

function toForm(settings: BudgetSettingsDetails, firstDay: string): OverallBudgetUpdate {
  return {
    amount:
      settings.overall_amount_paise === null
        ? ''
        : formatAmountInput(settings.overall_amount_paise),
    period: settings.overall_period,
    start_date: settings.overall_start_date ?? firstDay,
  };
}
