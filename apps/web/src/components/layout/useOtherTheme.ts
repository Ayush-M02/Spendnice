'use client';

import { Moon, Sun } from 'lucide-react';
import { useSyncExternalStore } from 'react';

import type { Theme } from '@/lib/theme';
import { shownTheme, subscribeToTheme, themeAttribute } from '@/lib/theme';

/** The theme that a switch would change to, light or dark. */
export function useOtherTheme(initialTheme: Theme) {
  // The server cannot see the system's choice, so it guesses light until the browser knows.
  const shown = useSyncExternalStore(
    subscribeToTheme,
    shownTheme,
    () => themeAttribute(initialTheme) ?? 'light',
  );
  return shown === 'dark'
    ? ({ other: 'light', icon: Sun } as const)
    : ({ other: 'dark', icon: Moon } as const);
}
