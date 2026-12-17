'use client';

import { Bell } from 'lucide-react';
import { Popover } from 'radix-ui';

import { popoverClass } from '@/components/ui/Menu';

/** A stub until M4 adds budgets, their alerts and the count. */
export function AlertBell() {
  return (
    <Popover.Root>
      <Popover.Trigger
        aria-label="Budget alerts"
        className="grid size-11 place-items-center rounded-pill text-ink-2 hover:bg-hover"
      >
        <Bell aria-hidden className="size-5" />
      </Popover.Trigger>
      <Popover.Portal>
        <Popover.Content
          align="end"
          sideOffset={8}
          collisionPadding={8}
          aria-label="Budget alerts"
          className={popoverClass}
        >
          <p className="px-3 pt-2 text-body-strong">Budget alerts</p>
          <p className="px-3 pt-1 pb-2 text-ink-2">
            No alerts. They appear here when a budget is close to its limit.
          </p>
        </Popover.Content>
      </Popover.Portal>
    </Popover.Root>
  );
}
