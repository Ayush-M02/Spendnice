'use client';

import { useEffect } from 'react';

import type { Theme } from '@/lib/theme';
import { parseTheme, setTheme } from '@/lib/theme';

/** Brings this device in line with the saved theme, after it was changed on another one. */
export function ThemeSync({ savedTheme }: { savedTheme: Theme }) {
  useEffect(() => {
    if (parseTheme(document.documentElement.dataset.theme) !== savedTheme) setTheme(savedTheme);
  }, [savedTheme]);
  return null;
}
