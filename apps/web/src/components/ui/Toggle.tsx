'use client';

import { Switch } from 'radix-ui';

interface ToggleProps {
  label: string;
  /** The id of text that explains the switch. */
  describedBy?: string;
  checked: boolean;
  onChange: (checked: boolean) => void;
}

/** An on or off switch that takes effect at once. */
export function Toggle({ label, describedBy, checked, onChange }: ToggleProps) {
  return (
    <Switch.Root
      aria-label={label}
      aria-describedby={describedBy}
      checked={checked}
      onCheckedChange={onChange}
      className="group flex min-h-11 w-11 shrink-0 items-center rounded-pill"
    >
      <span className="flex h-6 w-11 items-center rounded-pill bg-ink-3 p-0.75 transition-colors group-data-[state=checked]:bg-brand">
        <Switch.Thumb className="size-4.5 rounded-pill bg-surface transition-transform data-[state=checked]:translate-x-5" />
      </span>
    </Switch.Root>
  );
}
