'use client';

import type { Theme } from '@/lib/theme';
import { setTheme } from '@/lib/theme';

import { useOtherTheme } from './useOtherTheme';

interface ThemeButtonProps {
  initialTheme: Theme;
  /** Replaces changing it on this device only, for people who are signed in. */
  onChoose?: (theme: Theme) => void;
}

/** Switches between light and dark. */
export function ThemeButton({ initialTheme, onChoose = setTheme }: ThemeButtonProps) {
  const { other, icon: Icon } = useOtherTheme(initialTheme);
  return (
    <button
      type="button"
      aria-label={`Switch to ${other} theme`}
      onClick={() => onChoose(other)}
      className="grid size-11 place-items-center rounded-pill text-ink-2 hover:bg-hover"
    >
      <Icon aria-hidden className="size-5" />
    </button>
  );
}
