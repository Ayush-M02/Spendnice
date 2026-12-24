import type { Route } from 'next';
import Link from 'next/link';

import type { AlertsOverview, CategoryDetails } from '@/api';
import { Banner } from '@/components/ui/Banner';
import { formatMonth } from '@/lib/format';

import { alertText } from './labels';

interface CrossedBannerProps {
  overview: AlertsOverview;
  categories: readonly CategoryDetails[];
  /** The alerts' own place on the page. */
  alertsHref: Route;
}

/** Red, at the top of Budget, while any budget of the month is over its limit (§6). */
export function CrossedBanner({ overview, categories, alertsHref }: CrossedBannerProps) {
  // By the figures, not the state: a budget repeatedly over may be under its limit now.
  const over = overview.alerts_enabled ? overview.alerts.filter((alert) => alert.is_over) : [];
  const [first] = over;
  if (!first) return null;
  const names = over.map((alert) =>
    alert.category_id === null
      ? 'Your overall budget'
      : (categories.find(({ id }) => id === alert.category_id)?.name ?? alert.category_id),
  );
  // "A", "A and B", "A, B and 2 more".
  const listed =
    names.length > 2
      ? `${names.slice(0, 2).join(', ')} and ${names.length - 2} more`
      : names.join(' and ');
  const verb = names.length > 1 ? 'have' : 'has';
  return (
    <Banner variant="error">
      <span className="flex flex-col gap-1">
        <b className="font-semibold">
          {listed} {verb} crossed the limit in {formatMonth(overview.month)}.
        </b>
        <span className="text-small text-ink-2">
          {alertText(first, overview.humour_enabled)}{' '}
          <Link href={alertsHref} className="font-semibold text-brand underline">
            See all alerts
          </Link>
        </span>
      </span>
    </Banner>
  );
}
