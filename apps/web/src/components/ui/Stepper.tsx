import type { Route } from 'next';
import { ChevronLeft, ChevronRight } from 'lucide-react';
import type { ReactNode } from 'react';

import { Button, ButtonLink } from './Button';

interface StepperProps {
  /** What is on show, such as "December 2026". */
  label: string;
  /** "month" or "week", for the arrows' names. */
  unit: string;
  /** Where each arrow goes; null where it is disabled. */
  earlierHref: Route | null;
  laterHref: Route | null;
}

/** Previous and next arrows around the period on show. The API decides where they lead. */
export function Stepper({ label, unit, earlierHref, laterHref }: StepperProps) {
  const arrow = (href: Route | null, name: string, icon: ReactNode) =>
    href ? (
      <ButtonLink
        href={href}
        scroll={false}
        variant="ghost"
        size="sm"
        aria-label={name}
        className="px-2"
      >
        {icon}
      </ButtonLink>
    ) : (
      <Button variant="ghost" size="sm" aria-label={name} disabled className="px-2">
        {icon}
      </Button>
    );
  return (
    <div className="inline-flex items-center gap-1 rounded-pill bg-surface p-1 shadow-card">
      {arrow(earlierHref, `Previous ${unit}`, <ChevronLeft aria-hidden className="size-5" />)}
      <span className="min-w-36 text-center text-body-strong whitespace-nowrap">{label}</span>
      {arrow(laterHref, `Next ${unit}`, <ChevronRight aria-hidden className="size-5" />)}
    </div>
  );
}
