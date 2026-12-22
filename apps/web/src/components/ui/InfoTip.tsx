'use client';

import { Info } from 'lucide-react';
import { Popover } from 'radix-ui';
import type { ReactNode } from 'react';

interface InfoTipProps {
  /** Names the button: "About Available balance". */
  label: string;
  children: ReactNode;
}

/** An explanation behind an info button. Opens on click, tap or Enter, so phones get it too. */
export function InfoTip({ label, children }: InfoTipProps) {
  return (
    <Popover.Root>
      <Popover.Trigger
        aria-label={label}
        className="inline-grid size-11 place-items-center rounded-pill text-ink-3 hover:bg-hover hover:text-ink md:size-7"
      >
        <Info aria-hidden className="size-4" />
      </Popover.Trigger>
      <Popover.Portal>
        <Popover.Content
          side="top"
          sideOffset={6}
          collisionPadding={12}
          className="z-50 max-w-72 rounded-sm bg-ink px-3 py-2 text-small text-surface shadow-pop"
        >
          {children}
          <Popover.Arrow className="fill-ink" />
        </Popover.Content>
      </Popover.Portal>
    </Popover.Root>
  );
}
