'use client';

import { Bell, Smile } from 'lucide-react';
import { useEffect, useId, useRef } from 'react';

import type { AlertsOverview, CategoryDetails } from '@/api';
import { usePreferencesUpdate } from '@/api';
import { Button } from '@/components/ui/Button';
import { EmptyState } from '@/components/ui/EmptyState';
import { Toggle } from '@/components/ui/Toggle';
import { useApiMutation } from '@/lib/api/mutation';
import { formatMonth } from '@/lib/format';
import { useSavedPreference } from '@/lib/useSavedPreference';

import { AlertCard } from './AlertCard';

interface BudgetAlertsProps {
  overview: AlertsOverview;
  categories: readonly CategoryDetails[];
}

/** The month's alerts, most urgent first, with the switch for funny comments (§6.3). */
export function BudgetAlerts({ overview, categories }: BudgetAlertsProps) {
  const month = formatMonth(overview.month);
  const toneId = useId();
  const [humour, setHumour] = useSavedPreference(
    'humour_enabled',
    overview.humour_enabled,
    (now) => (now.humour_enabled ? 'Funny comments on' : 'Funny comments off'),
  );
  const turnOn = useApiMutation(usePreferencesUpdate, {
    inOrder: 'preferences',
    successMessage: 'Budget alerts on',
  });
  const heading = useRef<HTMLDivElement>(null);
  // A link from the bell (`/budget#alerts`) may arrive before this part has streamed in.
  useEffect(() => {
    if (window.location.hash === '#alerts') heading.current?.scrollIntoView({ block: 'start' });
  }, []);

  return (
    <div ref={heading} className="flex scroll-mt-20 flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-section-title">Budget alerts</h2>
        {overview.alerts_enabled && (
          <label className="flex items-center gap-2 text-body-strong">
            <Smile aria-hidden className="size-4 text-ink-2" />
            Funny comments
            <Toggle
              label="Funny comments"
              describedBy={toneId}
              checked={humour}
              onChange={setHumour}
            />
          </label>
        )}
      </div>
      {!overview.alerts_enabled ? (
        <EmptyState
          icon={<Bell aria-hidden className="size-7" />}
          title="Budget alerts are off"
          actions={
            <Button
              size="sm"
              variant="secondary"
              loading={turnOn.isPending}
              onClick={() => turnOn.mutate({ data: { alerts_enabled: true } })}
            >
              Turn alerts on
            </Button>
          }
        >
          Turn them on to get a nudge when you get close to or cross a budget.
        </EmptyState>
      ) : overview.alerts.length === 0 ? (
        <p className="text-ink-2">
          {month} has no budgets, so there is nothing to flag. Set an overall or category budget to
          get alerts.
        </p>
      ) : (
        <>
          <p id={toneId} className="text-small text-ink-2">
            Alerts use your spending in {month} and the 3 months before it.{' '}
            {humour
              ? 'Overspending gets a joke; staying on budget gets a cheer. Switch off for plain, factual alerts.'
              : 'Showing plain, factual alerts.'}
          </p>
          <ul className="grid gap-3 md:grid-cols-2">
            {overview.alerts.map((alert) => (
              <AlertCard
                key={alert.category_id ?? 'overall'}
                alert={alert}
                categories={categories}
                humour={humour}
              />
            ))}
          </ul>
        </>
      )}
    </div>
  );
}
