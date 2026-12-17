'use client';

import { Moon, Sun } from 'lucide-react';
import { useSyncExternalStore } from 'react';

import type { Theme } from '@/lib/theme';
import { setTheme, shownTheme, subscribeToTheme, themeAttribute } from '@/lib/theme';

/** Switches between light and dark, for pages without Settings. */
export function ThemeButton({ initialTheme }: { initialTheme: Theme }) {
  // The server cannot see the system's choice, so it guesses light until the browser knows.
  const shown = useSyncExternalStore(
    subscribeToTheme,
    shownTheme,
    () => themeAttribute(initialTheme) ?? 'light',
  );
  const next = shown === 'dark' ? 'light' : 'dark';
  const Icon = shown === 'dark' ? Sun : Moon;
  return (
    <button
      type="button"
      aria-label={`Switch to ${next} theme`}
      onClick={() => setTheme(next)}
      className="grid size-11 place-items-center rounded-pill text-ink-2 hover:bg-hover"
    >
      <Icon aria-hidden className="size-5" />
    </button>
  );
}
