'use client';

import { useLiveSync } from '@/lib/useLiveSync';

/** Shows changes made on the person's other devices, on every page of the app. */
export function LiveSync() {
  useLiveSync();
  return null;
}
