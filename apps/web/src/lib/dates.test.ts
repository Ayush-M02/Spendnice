import { expect, it } from 'vitest';

import { todayIn } from './dates';

it('gives the date in the time zone, not the browser’s', () => {
  // 20:00 UTC on 11 Dec is already 12 Dec in India, and still 11 Dec in New York.
  const evening = new Date('2026-12-11T20:00:00Z');
  expect(todayIn('Asia/Kolkata', evening)).toBe('2026-12-12');
  expect(todayIn('America/New_York', evening)).toBe('2026-12-11');
});
