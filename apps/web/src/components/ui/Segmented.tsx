'use client';

import { RadioGroup } from 'radix-ui';
import type { ReactNode } from 'react';

interface SegmentedProps<T extends string> {
  label: string;
  value: T;
  options: readonly { value: T; label: string; icon?: ReactNode }[];
  onChange: (value: T) => void;
  disabled?: boolean;
}

/**
 * A pill of two or more choices, one of them chosen. With three or more, phones show only the
 * labels, so the pill fits a 360px screen.
 */
export function Segmented<T extends string>({
  label,
  value,
  options,
  onChange,
  disabled = false,
}: SegmentedProps<T>) {
  const crowded = options.length > 2;
  return (
    <RadioGroup.Root
      value={value}
      onValueChange={(chosen) => {
        const option = options.find((candidate) => candidate.value === chosen);
        if (option) onChange(option.value);
      }}
      disabled={disabled}
      aria-label={label}
      orientation="horizontal"
      className="inline-flex gap-1 rounded-pill bg-surface-2 p-1"
    >
      {options.map((option) => (
        <RadioGroup.Item
          key={option.value}
          value={option.value}
          className="inline-flex min-h-11 items-center gap-1.5 rounded-pill px-4 text-small font-medium text-ink-2 enabled:hover:bg-hover disabled:cursor-not-allowed disabled:opacity-60 data-[state=checked]:bg-brand-weak data-[state=checked]:text-ink"
        >
          {option.icon && (
            <span className={crowded ? 'contents max-sm:hidden' : 'contents'}>{option.icon}</span>
          )}
          {option.label}
        </RadioGroup.Item>
      ))}
    </RadioGroup.Root>
  );
}
