import { describe, expect, it } from 'vitest';

import {
  formatMonthAbbr,
  formatMonthRange,
  firstName,
  formatAmountInput,
  formatCount,
  formatDate,
  formatDateShort,
  formatFileSize,
  formatINR,
  formatMonth,
  formatMonthShort,
  formatOneDecimal,
  formatPhone,
  formatRange,
  formatTenths,
  initials,
} from './format';

describe('formatINR', () => {
  it.each([
    [0, '₹0'],
    [45_000, '₹450'],
    [15_000_000, '₹1,50,000'],
    [1_000_000_000, '₹1,00,00,000'],
    [123_450, '₹1,234.50'],
    [7, '₹0.07'],
    [-45_000, '−₹450'],
  ])('formats %i paise as %s', (paise, text) => {
    expect(formatINR(paise)).toBe(text);
  });

  it('signs income and expenses', () => {
    expect(formatINR(6_000_000, { sign: 'income' })).toBe('+₹60,000');
    expect(formatINR(45_000, { sign: 'expense' })).toBe('−₹450');
  });

  it('refuses amounts that are not whole paise', () => {
    expect(() => formatINR(0.5)).toThrow(RangeError);
    expect(() => formatINR(Number.NaN)).toThrow(RangeError);
  });
});

describe('dates', () => {
  it('formats single dates', () => {
    expect(formatDate('2026-12-01')).toBe('01 Dec 2026');
    expect(formatDateShort('2026-09-30')).toBe('30 Sep');
  });

  it('formats ranges', () => {
    expect(formatRange('2026-12-01', '2026-12-11')).toBe('01 Dec – 11 Dec 2026');
    expect(formatRange('2026-12-28', '2027-01-03')).toBe('28 Dec 2026 – 03 Jan 2027');
    expect(formatRange('2026-12-01', '2026-12-01')).toBe('01 Dec 2026');
  });

  it.each(['', '2026-13-01', '11 Dec 2026', '2026-12-11T00:00:00Z'])('refuses %j', (text) => {
    expect(() => formatDate(text)).toThrow(RangeError);
  });
});

it('formats file sizes', () => {
  expect(formatFileSize(10_485_760)).toBe('10 MB');
});

it('groups a phone number the way it is said', () => {
  expect(formatPhone('9876543210')).toBe('98765 43210');
});

it.each([
  ['Ananya Iyer', 'AI', 'Ananya'],
  ['  ananya   r. iyer ', 'AR', 'ananya'],
  ['Madonna', 'M', 'Madonna'],
  ['अनन्या अय्यर', 'अअ', 'अनन्या'],
])('shortens the name %j', (name, letters, first) => {
  expect(initials(name)).toBe(letters);
  expect(firstName(name)).toBe(first);
});

it('writes an amount the way it would be typed, without rounding', () => {
  expect(formatAmountInput(45050)).toBe('450.50');
  expect(formatAmountInput(45000)).toBe('450');
  expect(formatAmountInput(5)).toBe('0.05');
  expect(formatAmountInput(1000000000)).toBe('10000000');
  expect(() => formatAmountInput(-1)).toThrow(RangeError);
});

it('groups counts the Indian way', () => {
  expect(formatCount(125000)).toBe('1,25,000');
});

describe('formatMonth', () => {
  it('names the month of any of its days', () => {
    expect(formatMonth('2026-12-01')).toBe('December 2026');
    expect(formatMonth('2027-01-31')).toBe('January 2027');
  });
});

describe('formatOneDecimal and formatMonthShort', () => {
  it.each([
    [20, '2.0'],
    [0, '0.0'],
    [7, '0.7'],
    [123, '12.3'],
    [-5, '−0.5'],
  ])('writes %i tenths as %s', (tenths, text) => {
    expect(formatOneDecimal(tenths)).toBe(text);
  });

  it('names a month briefly', () => {
    expect(formatMonthShort('2028-08-01')).toBe('Aug 2028');
  });
});

describe('formatTenths', () => {
  it.each([
    [125, '12.5%'],
    [0, '0.0%'],
    [5, '0.5%'],
    [1000, '100.0%'],
    [123456, '12,345.6%'],
    [-5, '−0.5%'],
    [-1000, '−100.0%'],
  ])('formats %i tenths as %s', (tenths, text) => {
    expect(formatTenths(tenths)).toBe(text);
  });

  it('refuses parts of a tenth', () => {
    expect(() => formatTenths(12.5)).toThrow(RangeError);
  });
});

describe('formatMonthRange', () => {
  it.each([
    ['2026-09-01', '2026-11-30', 'Sep–Nov 2026'],
    ['2026-11-01', '2026-11-30', 'Nov 2026'],
    ['2026-11-01', '2027-01-31', 'Nov 2026–Jan 2027'],
  ])('%s to %s is %s', (from, to, text) => {
    expect(formatMonthRange(from, to)).toBe(text);
  });
});

describe('formatMonthAbbr', () => {
  it('names the month only', () => {
    expect(formatMonthAbbr('2026-12-01')).toBe('Dec');
    expect(formatMonthAbbr('2027-01-31')).toBe('Jan');
  });
});
