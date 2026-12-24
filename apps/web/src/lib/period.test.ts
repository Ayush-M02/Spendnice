import { describe, expect, it } from 'vitest';

import {
  budgetHref,
  budgetParams,
  budgetTab,
  paramsOf,
  periodHref,
  periodParams,
  stepHref,
} from './period';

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

describe('paramsOf', () => {
  const base = { is_partial: false, earlier_from: null, later_from: null };
  it('names the exact period the API resolved', () => {
    expect(
      paramsOf({ ...base, mode: 'month', date_from: '2026-12-01', date_to: '2026-12-31' }),
    ).toEqual({ mode: 'month', m: '2026-12' });
    expect(
      paramsOf({ ...base, mode: 'week', date_from: '2026-12-14', date_to: '2026-12-20' }),
    ).toEqual({ mode: 'week', from: '2026-12-14' });
    expect(
      paramsOf({ ...base, mode: 'custom', date_from: '2026-12-02', date_to: '2026-12-09' }),
    ).toEqual({ mode: 'custom', from: '2026-12-02', to: '2026-12-09' });
  });
});

describe('the Budget page month', () => {
  it('reads the month from the search params', () => {
    expect(budgetParams({ month: '2026-11' })).toEqual({ month: '2026-11' });
    expect(budgetParams({ month: ['2026-10', '2026-11'] })).toEqual({ month: '2026-10' });
    expect(budgetParams({ month: '' })).toEqual({});
    expect(budgetParams({ m: '2026-11' })).toEqual({});
  });

  it('links to a month by its first day, or to the current month', () => {
    expect(budgetHref('2026-11-01')).toBe('/budget?month=2026-11');
    expect(budgetHref()).toBe('/budget');
  });
});

describe('the Budget page tab', () => {
  it('reads the Category-wise tab, and anything else as Overall', () => {
    expect(budgetTab({ tab: 'category' })).toBe('category');
    expect(budgetTab({ tab: 'overall' })).toBe('overall');
    expect(budgetTab({ tab: 'nope' })).toBe('overall');
    expect(budgetTab({})).toBe('overall');
  });

  it('keeps the tab in the address, and leaves Overall out', () => {
    expect(budgetHref('2026-11-01', 'category')).toBe('/budget?tab=category&month=2026-11');
    expect(budgetHref(undefined, 'category')).toBe('/budget?tab=category');
    expect(budgetHref('2026-11-01', 'overall')).toBe('/budget?month=2026-11');
  });
});
