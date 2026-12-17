'use client';

import { usePreferencesUpdate } from '@/api';
import { useApiMutation } from '@/lib/api/mutation';
import type { Theme } from '@/lib/theme';
import { setTheme } from '@/lib/theme';

/** Change the theme here at once, and save it as the one that new devices start with. */
export function useThemeChoice({ successMessage }: { successMessage?: string } = {}) {
  const save = useApiMutation(usePreferencesUpdate, {
    inOrder: 'preferences',
    ...(successMessage && { successMessage }),
  });
  return (theme: Theme) => {
    setTheme(theme);
    save.mutate({ data: { theme } });
  };
}
