'use client';

import { Monitor, Moon, Sun } from 'lucide-react';
import { RadioGroup } from 'radix-ui';
import { useState } from 'react';

import type { Theme } from '@/lib/theme';
import { parseTheme, setTheme, THEMES } from '@/lib/theme';

const OPTIONS = {
  light: { label: 'Light', icon: Sun },
  dark: { label: 'Dark', icon: Moon },
  system: { label: 'System', icon: Monitor },
} as const;

export function ThemeToggle({ initialTheme }: { initialTheme: Theme }) {
  const [theme, setSelected] = useState(initialTheme);

  function choose(value: string) {
    const next = parseTheme(value);
    setSelected(next);
    setTheme(next);
  }

  return (
    <RadioGroup.Root
      value={theme}
      onValueChange={choose}
      aria-label="Theme"
      orientation="horizontal"
      className="inline-flex gap-1 rounded-pill bg-surface-2 p-1"
    >
      {THEMES.map((option) => {
        const { label, icon: Icon } = OPTIONS[option];
        return (
          <RadioGroup.Item
            key={option}
            value={option}
            className="inline-flex min-h-11 items-center gap-2 rounded-pill px-4 text-label text-ink-2 hover:bg-hover data-[state=checked]:bg-brand-weak data-[state=checked]:text-ink"
          >
            <Icon aria-hidden className="size-4" />
            {label}
          </RadioGroup.Item>
        );
      })}
    </RadioGroup.Root>
  );
}
