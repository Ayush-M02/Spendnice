import { describe, expect, it } from 'vitest';

import { periodHref, periodParams, stepHref } from './period';

describe('periodParams', () => {
  it('keeps the period keys that hold something', () => {
    expect(periodParams({ mode: 'month', m: '2026-11', to: '', from: undefined })).toEqual({
      mode: 'month',
      m: '2026-11',
    });
  });

  it('takes the first of a repeated key and ignores others', () => {
    expect(periodParams({ from: ['2026-12-01', '2026-12-09'], user_id: 'x' })).toEqual({
      from: '2026-12-01',
    });
  });
});

describe('periodHref', () => {
  it('is the bare page for the current month', () => {
    expect(periodHref({})).toBe('/wallet');
  });

  it('writes the parameters in a fixed order', () => {
    expect(periodHref({ to: '2026-12-09', from: '2026-12-01', mode: 'custom' })).toBe(
      '/wallet?mode=custom&from=2026-12-01&to=2026-12-09',
    );
  });
});

describe('stepHref', () => {
  it('names a month by its first day, and a week by its Monday', () => {
    expect(stepHref('month', '2026-11-01')).toBe('/wallet?mode=month&m=2026-11');
    expect(stepHref('week', '2026-12-14')).toBe('/wallet?mode=week&from=2026-12-14');
  });
});
