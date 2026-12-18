'use client';

import { RadioGroup } from 'radix-ui';

import { useSavedValue } from '@/lib/useSavedValue';
import type { Theme } from '@/lib/theme';
import { parseTheme } from '@/lib/theme';
import { useThemeChoice } from '@/lib/useThemeChoice';

const OPTIONS = [
  { value: 'light', label: 'Light', panes: ['light'] },
  { value: 'dark', label: 'Dark', panes: ['dark'] },
  { value: 'system', label: 'System default', panes: ['light', 'dark'] },
] as const;

export function ThemePicker({ savedTheme }: { savedTheme: Theme }) {
  const [shown, show] = useSavedValue(savedTheme);
  const chooseTheme = useThemeChoice({ successMessage: 'Theme updated' });
  return (
    <RadioGroup.Root
      value={shown}
      onValueChange={(value) => {
        const theme = parseTheme(value);
        show(theme);
        chooseTheme(theme);
      }}
      aria-label="Theme"
      orientation="horizontal"
      className="grid max-w-lg grid-cols-3 gap-3"
    >
      {OPTIONS.map(({ value, label, panes }) => (
        <RadioGroup.Item
          key={value}
          value={value}
          className="flex flex-col gap-2 rounded-md border border-line-2 p-2 text-small font-medium hover:bg-hover data-[state=checked]:border-brand data-[state=checked]:bg-brand-weak"
        >
          <span aria-hidden className="flex h-16 overflow-hidden rounded-sm border border-line">
            {panes.map((theme) => (
              <span
                key={theme}
                data-theme={theme}
                className="flex grow flex-col gap-1.5 bg-bg p-2.5"
              >
                <span className="h-2 w-3/5 rounded-pill bg-brand" />
                <span className="grow rounded-sm bg-surface" />
              </span>
            ))}
          </span>
          {label}
        </RadioGroup.Item>
      ))}
    </RadioGroup.Root>
  );
}
