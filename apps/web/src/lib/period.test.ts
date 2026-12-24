import { describe, expect, it } from 'vitest';

import {
  budgetHref,
  budgetParams,
  budgetAddress,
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
    expect(budgetHref({ month: '2026-11-01' })).toBe('/budget?month=2026-11');
    expect(budgetHref()).toBe('/budget');
  });
});

describe('the Budget page tabs', () => {
  it('reads the tabs, and anything unknown as the default', () => {
    expect(budgetAddress({ tab: 'category', view: 'actual', month: '2026-11' })).toEqual({
      month: '2026-11',
      tab: 'category',
      view: 'actual',
    });
    expect(budgetAddress({ tab: 'nope', view: 'nope' })).toEqual({
      month: undefined,
      tab: 'overall',
      view: 'alerts',
    });
  });

  it('keeps the tabs in the address, and leaves the defaults out', () => {
    expect(budgetHref({ month: '2026-11-01', tab: 'category' })).toBe(
      '/budget?tab=category&month=2026-11',
    );
    expect(budgetHref({ tab: 'category', view: 'actual' })).toBe(
      '/budget?tab=category&view=actual',
    );
    expect(budgetHref({ month: '2026-11', tab: 'overall', view: 'alerts' })).toBe(
      '/budget?month=2026-11',
    );
  });
});
