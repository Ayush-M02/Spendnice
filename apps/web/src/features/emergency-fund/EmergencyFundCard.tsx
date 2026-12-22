'use client';

import { CircleAlert, CircleCheck } from 'lucide-react';
import { useCallback, useEffect, useRef, useState } from 'react';
import { useForm, useWatch } from 'react-hook-form';

import type { EmergencyFundDetails, EmergencyFundUpdate, FundResultDetails } from '@/api';
import { schemas, useEmergencyFundSave, useEmergencyFundSuggestedEssentials } from '@/api';
import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { Chip } from '@/components/ui/Chip';
import { SelectField } from '@/components/ui/Select';
import { TextField } from '@/components/ui/TextField';
import { applyFieldErrors } from '@/lib/api/errors';
import { formResolver } from '@/lib/api/form';
import { useApiMutation } from '@/lib/api/mutation';
import {
  formatAmountInput,
  formatINR,
  formatMonthShort,
  formatOneDecimal,
  formatRange,
} from '@/lib/format';
import { showToast } from '@/lib/toast';
import { useDebounced } from '@/lib/useDebounced';

import { MonthsMeter } from './MonthsMeter';

/** PRODUCT_SPEC §4.4: inputs save themselves this long after the last change. */
const SAVE_AFTER_MS = 600;
const MONTH_CHOICES = [3, 6, 9, 12] as const;

const STATUS = {
  fully_covered: { label: 'Fully covered', variant: 'income', icon: CircleCheck },
  building_well: { label: 'Building well', variant: 'brand', icon: null },
  below_3_months: { label: 'Below 3 months', variant: 'warning', icon: CircleAlert },
} as const;

const toForm = (fund: EmergencyFundDetails): EmergencyFundUpdate => ({
  essentials: formatAmountInput(fund.essentials_paise),
  target_months: fund.target_months as EmergencyFundUpdate['target_months'],
  current_savings: formatAmountInput(fund.current_savings_paise),
  monthly_contribution: formatAmountInput(fund.monthly_contribution_paise),
});
/** The saved inputs, to tell a change made elsewhere from the one just saved here. */
const inputsOf = (fund: EmergencyFundDetails) =>
  [
    fund.essentials_paise,
    fund.target_months,
    fund.current_savings_paise,
    fund.monthly_contribution_paise,
  ].join('/');

interface EmergencyFundCardProps {
  /** As saved, with its result, loaded with the page. */
  fund: EmergencyFundDetails;
}

/** Four inputs that save themselves, and the API's result for them (§4.4). */
export function EmergencyFundCard({ fund }: EmergencyFundCardProps) {
  // Also given to each input, so the HTML from the server shows them before the page hydrates.
  const [initial] = useState(() => toForm(fund));
  const form = useForm<EmergencyFundUpdate>({
    resolver: formResolver(schemas.EmergencyFundSaveBody),
    defaultValues: initial,
  });
  // What the result shows: the newest of what the page loaded and what a save returned.
  const [shown, setShown] = useState(fund);
  // The form's values when a save was last tried, so each settled change is tried once.
  const tried = useRef(JSON.stringify(toForm(fund)));
  // The inputs as last known to be saved, here or elsewhere.
  const known = useRef(inputsOf(fund));

  const save = useApiMutation(useEmergencyFundSave, {
    inOrder: 'emergency-fund',
    onSuccess: (saved) => {
      known.current = inputsOf(saved);
      setShown(saved);
    },
    onError: (error) => {
      const onField = applyFieldErrors(form, error);
      // Not the values' fault, such as no connection: the next change or blur tries again.
      if (!onField) tried.current = '';
      return onField;
    },
  });
  const { mutate, isPending, isError } = save;

  // Saves once typing stops, or at once when a field is left, so a click elsewhere (another
  // period, another page) can't drop what was typed. Each set of values is tried once: an
  // empty field shows its message here, other mistakes come back from the API.
  const trySave = useCallback(
    (values: string) => {
      if (values === tried.current) return;
      tried.current = values;
      void form.handleSubmit((data) => mutate({ data }))();
    },
    [form, mutate],
  );
  const saveNow = () => trySave(JSON.stringify(form.getValues()));
  const values = useWatch({ control: form.control });
  const settled = useDebounced(JSON.stringify(values), SAVE_AFTER_MS);
  useEffect(() => trySave(settled), [settled, trySave]);

  // A change saved on another device arrives with a refresh. It replaces the inputs unless
  // something typed here is still waiting to be saved. The refresh after a save made here
  // brings back the same inputs, so it changes nothing.
  useEffect(() => {
    const incoming = inputsOf(fund);
    if (incoming === known.current) return;
    known.current = incoming;
    if (JSON.stringify(form.getValues()) !== tried.current || isPending) return;
    const next = toForm(fund);
    tried.current = JSON.stringify(next);
    form.reset(next);
    setShown(fund);
  }, [fund, form, isPending]);

  const suggestion = useEmergencyFundSuggestedEssentials({ query: { enabled: false, retry: 1 } });
  const fillAverage = async () => {
    const { data, error } = await suggestion.refetch();
    if (!data) {
      showToast({ variant: 'error', title: error?.message ?? 'Something went wrong.' });
      return;
    }
    if (data.essentials_paise === 0) {
      showToast({
        variant: 'info',
        title: `No spending on essentials from ${formatRange(data.date_from, data.date_to)}`,
      });
      return;
    }
    form.setValue('essentials', formatAmountInput(data.essentials_paise), {
      shouldDirty: true,
      shouldValidate: true,
    });
  };

  const status = STATUS[shown.result.status];
  const { errors } = form.formState;
  return (
    <Card
      title="Emergency fund calculator"
      actions={
        <span className="flex items-center gap-2">
          <span role="status" className="text-small text-ink-2">
            {isPending ? 'Saving…' : isError ? 'Not saved' : ''}
          </span>
          <Chip
            variant={status.variant}
            icon={status.icon && <status.icon aria-hidden className="size-3.5" />}
          >
            {status.label}
          </Chip>
        </span>
      }
    >
      <form noValidate onSubmit={(event) => event.preventDefault()} className="flex flex-col gap-5">
        {/* Leaving any field saves at once. */}
        <div className="grid gap-3 sm:grid-cols-2" onBlur={saveNow}>
          <div className="flex flex-col gap-1">
            <TextField
              label="Monthly essentials"
              inputMode="decimal"
              autoComplete="off"
              startText="₹"
              error={errors.essentials?.message}
              defaultValue={initial.essentials}
              {...form.register('essentials')}
            />
            <Button
              variant="ghost"
              size="sm"
              className="self-start px-2"
              loading={suggestion.isFetching}
              onClick={() => void fillAverage()}
            >
              Use my average
            </Button>
          </div>
          <SelectField
            label="Target months"
            error={errors.target_months?.message}
            defaultValue={initial.target_months}
            {...form.register('target_months', { setValueAs: Number })}
          >
            {MONTH_CHOICES.map((months) => (
              <option key={months} value={months}>
                {months} months
              </option>
            ))}
          </SelectField>
          <TextField
            label="Current savings"
            inputMode="decimal"
            autoComplete="off"
            startText="₹"
            error={errors.current_savings?.message}
            defaultValue={initial.current_savings}
            {...form.register('current_savings')}
          />
          <TextField
            label="Monthly contribution"
            inputMode="decimal"
            autoComplete="off"
            startText="₹"
            error={errors.monthly_contribution?.message}
            defaultValue={initial.monthly_contribution}
            {...form.register('monthly_contribution')}
          />
        </div>
        <Result result={shown.result} months={shown.target_months} />
      </form>
    </Card>
  );
}

function Result({ result, months }: { result: FundResultDetails; months: number }) {
  const goal =
    result.goal === 'reached'
      ? 'Reached'
      : result.goal === 'month' && result.goal_month
        ? formatMonthShort(result.goal_month)
        : '—';
  return (
    <section aria-label="Result" className="flex flex-col gap-3 border-t border-line pt-4">
      <p className="flex flex-wrap items-baseline gap-2">
        <span className="text-figure tabular-nums">{formatOneDecimal(result.coverage_tenths)}</span>
        <span className="text-ink-2">of {months} months covered</span>
      </p>
      <MonthsMeter months={months} coverageTenths={result.coverage_tenths} />
      <dl className="grid grid-cols-3 gap-3">
        <Figure label="Target">{formatINR(result.target_paise)}</Figure>
        <Figure label="Still needed">
          <span className={result.still_needed_paise > 0 ? 'text-expense' : 'text-income'}>
            {formatINR(result.still_needed_paise)}
          </span>
        </Figure>
        <Figure label="Goal reached">{goal}</Figure>
      </dl>
    </section>
  );
}

function Figure({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex min-w-0 flex-col gap-0.5">
      <dt className="text-small text-ink-2">{label}</dt>
      <dd className="text-body-strong break-words tabular-nums">{children}</dd>
    </div>
  );
}
