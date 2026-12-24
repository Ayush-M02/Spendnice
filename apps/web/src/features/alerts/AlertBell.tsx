'use client';

import { Bell } from 'lucide-react';
import Link from 'next/link';
import { Popover } from 'radix-ui';
import { useId, useState } from 'react';

import { useAlertsGet, useCategoriesList } from '@/api';
import { Chip } from '@/components/ui/Chip';
import { popoverClass } from '@/components/ui/Menu';

import { alertName, alertText, STATE_LABELS, STATE_TONES } from './labels';

const SHOWN = 5;

/** This month's alerts, shared by the bell and the Budget badge; saves refresh it. */
export const useCurrentAlerts = () =>
  useAlertsGet(undefined, { query: { staleTime: 60_000, retry: 1 } });

/** The bell: how many of this month's budgets need attention, and what they say (§6.5). */
export function AlertBell() {
  const [isOpen, setIsOpen] = useState(false);
  const countId = useId();
  const alerts = useCurrentAlerts();
  const categories = useCategoriesList({ query: { staleTime: Infinity, retry: 1 } });
  const count = alerts.data?.attention_count ?? 0;
  const needing = alerts.data?.alerts.filter(({ state }) => state !== 'ok') ?? [];
  return (
    <Popover.Root open={isOpen} onOpenChange={setIsOpen}>
      <Popover.Trigger
        aria-label="Budget alerts"
        aria-describedby={count > 0 ? countId : undefined}
        className="relative grid size-11 place-items-center rounded-pill text-ink-2 hover:bg-hover"
      >
        <Bell aria-hidden className="size-5" />
        {count > 0 && (
          <>
            <span
              aria-hidden
              className="absolute top-1 right-1 grid h-4.5 min-w-4.5 place-items-center rounded-pill bg-expense px-1 text-label font-semibold text-surface"
            >
              {count}
            </span>
            <span id={countId} className="sr-only">
              {count === 1 ? '1 budget needs attention' : `${count} budgets need attention`}
            </span>
          </>
        )}
      </Popover.Trigger>
      <Popover.Portal>
        <Popover.Content
          align="end"
          sideOffset={8}
          collisionPadding={8}
          aria-label="Budget alerts"
          className={`${popoverClass} w-80 max-w-[calc(100vw-1rem)]`}
        >
          <p className="px-3 pt-2 text-body-strong">Budget alerts</p>
          {alerts.isPending ? (
            <p role="status" className="px-3 pt-1 pb-2 text-ink-2">
              Loading
            </p>
          ) : alerts.isError ? (
            <p className="px-3 pt-1 pb-2 text-ink-2">We couldn&apos;t load your alerts.</p>
          ) : !alerts.data.alerts_enabled ? (
            <p className="px-3 pt-1 pb-2 text-ink-2">
              Budget alerts are off. Turn them on in{' '}
              <Link
                href="/settings"
                onClick={() => setIsOpen(false)}
                className="text-brand underline"
              >
                Settings
              </Link>
              .
            </p>
          ) : needing.length === 0 ? (
            <p className="px-3 pt-1 pb-2 text-ink-2">
              No alerts. They appear here when a budget is close to its limit.
            </p>
          ) : (
            <ul className="flex flex-col gap-1 px-3 pt-1 pb-2">
              {needing.slice(0, SHOWN).map((alert) => (
                <li key={alert.category_id ?? 'overall'} className="flex flex-col gap-1 py-1.5">
                  <span className="flex flex-wrap items-center gap-2">
                    <span className="text-body-strong">{alertName(alert, categories.data)}</span>
                    <Chip variant={STATE_TONES[alert.state]}>{STATE_LABELS[alert.state]}</Chip>
                  </span>
                  <span className="text-small text-ink-2">
                    {alertText(alert, alerts.data.humour_enabled)}
                  </span>
                </li>
              ))}
            </ul>
          )}
          <Link
            href="/budget#alerts"
            onClick={() => setIsOpen(false)}
            className="mx-1 mb-1 flex min-h-11 items-center rounded-sm px-2 text-body-strong text-brand hover:bg-hover"
          >
            See all on Budget
          </Link>
        </Popover.Content>
      </Popover.Portal>
    </Popover.Root>
  );
}

/** The count on the Budget link. The bell says it to screen readers, so this is hidden. */
export function AlertBadge() {
  const count = useCurrentAlerts().data?.attention_count ?? 0;
  if (count === 0) return null;
  return (
    <span
      aria-hidden
      className="absolute -top-1 -right-1.5 grid h-4 min-w-4 place-items-center rounded-pill bg-expense px-1 text-label leading-none font-semibold text-surface"
    >
      {count}
    </span>
  );
}
