'use client';

import { useState } from 'react';

/**
 * A value from the server that can be shown ahead of it while a change is being saved.
 * Fresh data from the server always replaces what was shown.
 */
export function useSavedValue<T>(saved: T): [shown: T, show: (value: T) => void] {
  const [shown, setShown] = useState(saved);
  const [lastSaved, setLastSaved] = useState(saved);
  if (saved !== lastSaved) {
    setLastSaved(saved);
    setShown(saved);
  }
  return [shown, setShown];
}
