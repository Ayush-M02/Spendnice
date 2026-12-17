'use client';

import type { ComponentProps } from 'react';

import { PasswordField } from '@/components/ui/PasswordField';

import type { Strength } from './passwordStrength';
import { passwordHint } from './passwordStrength';

const BARS = [1, 2, 3, 4] as const;
const COLORS: Record<Strength, string> = {
  0: 'bg-hover',
  1: 'bg-expense',
  2: 'bg-warning',
  3: 'bg-brand',
  4: 'bg-income',
};

interface NewPasswordFieldProps extends Omit<
  ComponentProps<typeof PasswordField>,
  'autoComplete' | 'hint' | 'value'
> {
  /** What has been typed, for the strength hint. */
  typed: string;
}

export function NewPasswordField({ typed, ...props }: NewPasswordFieldProps) {
  const { strength, text } = passwordHint(typed);
  return (
    <PasswordField
      {...props}
      autoComplete="new-password"
      hint={
        <>
          <div aria-hidden className="mb-1.5 grid grid-cols-4 gap-1">
            {BARS.map((bar) => (
              <div
                key={bar}
                className={`h-1.5 rounded-pill ${bar <= strength ? COLORS[strength] : COLORS[0]}`}
              />
            ))}
          </div>
          {/* The error says the same, so one is enough. */}
          {!props.error && (
            <p aria-live="polite" className="text-small text-ink-3">
              {text}
            </p>
          )}
        </>
      }
    />
  );
}
