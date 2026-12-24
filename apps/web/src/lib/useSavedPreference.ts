'use client';

import type { PreferencesDetails, PreferencesUpdate } from '@/api';
import { usePreferencesUpdate } from '@/api';
import { useApiMutation } from '@/lib/api/mutation';
import { useSavedValue } from '@/lib/useSavedValue';

/** One preference that saves as soon as it changes, and goes back if saving fails. */
export function useSavedPreference<TField extends keyof PreferencesUpdate>(
  field: TField,
  saved: PreferencesDetails[TField],
  successMessage: string | ((now: PreferencesDetails) => string),
) {
  const [shown, show] = useSavedValue(saved);
  const save = useApiMutation(usePreferencesUpdate, {
    inOrder: 'preferences',
    successMessage,
    onError: () => {
      show(saved);
      return false;
    },
  });
  function change(value: NonNullable<PreferencesUpdate[TField]>) {
    show(value as PreferencesDetails[TField]);
    save.mutate({ data: { [field]: value } as PreferencesUpdate });
  }
  return [shown, change] as const;
}
