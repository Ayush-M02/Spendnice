import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';

import type { PeriodDetails, WalletSummary } from '@/api';

import { BalanceBand, PeriodFilter, periodDays, periodLabel } from '.';

const router = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));
vi.mock('next/navigation', () => ({ useRouter: () => router }));

const december: PeriodDetails = {
  mode: 'month',
  date_from: '2026-12-01',
  date_to: '2026-12-21',
  is_partial: true,
  earlier_from: '2026-11-01',
  later_from: null,
};

const summary: WalletSummary = {
  today: '2026-12-21',
  first_transaction_date: '2026-09-01',
  transactions_recorded: 96,
  period: december,
  kpis: {
    starting_amount_paise: 59_410_00,
    income_paise: 60_000_00,
    total_expenses_paise: 23_767_00,
    saved_paise: 15_000_00,
    available_balance_paise: 80_643_00,
    spend_split: { spent_paise: 23_767_00, saved_paise: 15_000_00, available_paise: 80_643_00 },
  },
  comparison: {
    date_from: '2026-11-01',
    date_to: '2026-11-21',
    starting_amount_change_tenths: 409,
    total_expenses_change_tenths: -3,
  },
  categories: [],
};

describe('period words', () => {
  it('names months, weeks and custom periods', () => {
    expect(periodLabel(december)).toBe('December 2026');
    expect(periodDays(december)).toBe('01 Dec – 21 Dec 2026, month to date');
    const week = { ...december, mode: 'week' as const, date_from: '2026-12-21' };
    expect(periodLabel(week)).toBe('Week of 21 Dec 2026');
    expect(periodDays(week)).toBe('21 Dec 2026, week to date');
    const custom = { ...december, mode: 'custom' as const, is_partial: false };
    expect([periodLabel(custom), periodDays(custom)]).toEqual([
      'Custom range',
      '01 Dec – 21 Dec 2026',
    ]);
  });
});

describe('BalanceBand', () => {
  it('shows the three figures, their changes and the split', () => {
    render(<BalanceBand summary={summary} />);
    const band = screen.getByRole('region', { name: 'Balance' });
    expect(within(band).getAllByText('₹80,643')).toHaveLength(2);
    expect(within(band).getByText('₹59,410')).toBeVisible();
    expect(within(band).getAllByText('₹23,767')).toHaveLength(2);
    expect(within(band).getByText(/40\.9%/)).toHaveTextContent('Up40.9%');
    expect(within(band).getByText('vs 01 Nov 2026')).toBeVisible();
    // A change under half a percent is neither praised nor blamed.
    expect(within(band).getByText(/0\.3%/).closest('span')).toHaveClass('bg-hover');
    expect(within(band).getByText('vs 01 Nov – 21 Nov 2026')).toBeVisible();
    expect(
      screen.getByRole('img', { name: /Spent ₹23,767, Saved ₹15,000, Available ₹80,643/ }),
    ).toBeInTheDocument();
  });

  it('explains the balance with its own numbers', async () => {
    render(<BalanceBand summary={summary} />);
    await userEvent.click(screen.getByRole('button', { name: 'About Available balance' }));
    expect(await screen.findByRole('dialog')).toHaveTextContent(
      'Starting amount ₹59,410 + income ₹60,000 − expenses ₹23,767 − moved to savings and investments ₹15,000.',
    );
  });

  it('greys its figures until there is a first transaction', () => {
    const { rerender } = render(<BalanceBand summary={summary} />);
    expect(screen.getByText('₹59,410')).not.toHaveClass('text-ink-3');
    rerender(<BalanceBand summary={{ ...summary, first_transaction_date: null }} />);
    expect(screen.getByText('₹59,410')).toHaveClass('text-ink-3');
  });

  it('says when there is nothing to compare with', () => {
    render(
      <BalanceBand
        summary={{
          ...summary,
          period: { ...december, is_partial: false, date_to: '2026-12-31' },
          comparison: null,
        }}
      />,
    );
    expect(screen.getAllByText('No earlier data')).toHaveLength(2);
  });

  it('compares a whole month with the whole month before, and says when the earlier was zero', () => {
    render(
      <BalanceBand
        summary={{
          ...summary,
          period: { ...december, is_partial: false, date_to: '2026-12-31' },
          comparison: {
            ...summary.comparison!,
            date_to: '2026-11-30',
            total_expenses_change_tenths: null,
          },
        }}
      />,
    );
    expect(screen.getByText('vs November 2026: no data')).toBeVisible();
  });

  it('shows no arrow when nothing changed', () => {
    render(
      <BalanceBand
        summary={{
          ...summary,
          comparison: { ...summary.comparison!, starting_amount_change_tenths: 0 },
        }}
      />,
    );
    expect(screen.getByText('No change')).toBeVisible();
    expect(screen.queryByText('Up')).not.toBeInTheDocument();
  });
});

describe('PeriodFilter', () => {
  const renderFilter = (period: PeriodDetails = december) =>
    render(<PeriodFilter period={period} today="2026-12-21" firstTransactionDate="2026-09-03" />);

  it('steps back a month, and cannot step past this one', () => {
    renderFilter();
    expect(screen.getByRole('link', { name: 'Previous month' })).toHaveAttribute(
      'href',
      '/wallet?mode=month&m=2026-11',
    );
    expect(screen.getByRole('button', { name: 'Next month' })).toBeDisabled();
    expect(screen.getByText('December 2026')).toBeVisible();
  });

  it('steps between weeks by their Mondays', () => {
    renderFilter({
      ...december,
      mode: 'week',
      date_from: '2026-12-07',
      date_to: '2026-12-13',
      is_partial: false,
      earlier_from: '2026-11-30',
      later_from: '2026-12-14',
    });
    expect(screen.getByText('Week of 07 Dec')).toBeVisible();
    expect(screen.getByRole('link', { name: 'Next week' })).toHaveAttribute(
      'href',
      '/wallet?mode=week&from=2026-12-14',
    );
  });

  it('switches to the current week', async () => {
    renderFilter();
    await userEvent.click(screen.getByRole('radio', { name: 'Weekly' }));
    expect(router.push).toHaveBeenCalledWith('/wallet?mode=week', { scroll: false });
  });

  it('chooses a custom range within the dates allowed', async () => {
    renderFilter();
    await userEvent.click(screen.getByRole('radio', { name: 'Custom' }));
    const from = screen.getByLabelText('From');
    expect(from).toHaveValue('2026-12-01');
    expect(from).toHaveAttribute('min', '2026-09-03');
    expect(screen.getByLabelText('To')).toHaveAttribute('max', '2026-12-21');

    await userEvent.clear(from);
    await userEvent.type(from, '2026-12-20');
    await userEvent.clear(screen.getByLabelText('To'));
    await userEvent.type(screen.getByLabelText('To'), '2026-12-10');
    await userEvent.click(screen.getByRole('button', { name: 'Apply' }));
    expect(screen.getByRole('alert')).toHaveTextContent(
      'The start date must be on or before the end date.',
    );
    expect(router.push).not.toHaveBeenCalled();

    await userEvent.clear(from);
    await userEvent.type(from, '2026-12-05');
    await userEvent.click(screen.getByRole('button', { name: 'Apply' }));
    expect(router.push).toHaveBeenCalledWith('/wallet?mode=custom&from=2026-12-05&to=2026-12-10', {
      scroll: false,
    });
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  });

  it('starts a custom range no earlier than the first transaction', async () => {
    renderFilter({
      ...december,
      date_from: '2026-09-01',
      date_to: '2026-09-30',
      is_partial: false,
    });
    await userEvent.click(screen.getByRole('radio', { name: 'Custom' }));
    expect(screen.getByLabelText('From')).toHaveValue('2026-09-03');
  });
});
