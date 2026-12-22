import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import type { CategoryDetail, CategoryDetails, PeriodDetails } from '@/api';
import { Providers } from '@/components/layout/Providers';

import { SpendDonut } from '.';

const category = (id: string, name: string, icon: string, color: string): CategoryDetails => ({
  id,
  name,
  type: 'expense',
  color_token: color,
  icon,
  is_essential: false,
});
const categories = [
  category('rent', 'Rent & Housing', 'house', 'cat-rent'),
  category('food', 'Food & Dining', 'utensils', 'cat-food'),
  category('groc', 'Groceries', 'shopping-cart', 'cat-groc'),
];

const november: PeriodDetails = {
  mode: 'month',
  date_from: '2026-11-01',
  date_to: '2026-11-30',
  is_partial: false,
  earlier_from: '2026-10-01',
  later_from: '2026-12-01',
};

const spending = [
  { category_id: 'rent', amount_paise: 12_000_00, share_tenths: 828 },
  { category_id: 'food', amount_paise: 2_490_00, share_tenths: 172 },
];

const detail = (overrides: Partial<CategoryDetail> = {}): CategoryDetail => ({
  category_id: 'food',
  period: november,
  amount_paise: 2_490_00,
  share_tenths: 172,
  change_paise: 30_000,
  compared_with: { date_from: '2026-10-01', date_to: '2026-10-31' },
  transaction_count: 7,
  transactions: [
    {
      id: 't1',
      date: '2026-11-28',
      description: 'Chai stall',
      type: 'expense',
      category_id: 'food',
      amount_paise: 6_000,
      payment_method: 'upi',
      source: 'manual',
      attachment: null,
    },
  ],
  ...overrides,
});

let answer: () => Response;
const fetchMock = vi.fn<typeof fetch>();
beforeEach(() => {
  answer = () => Response.json(detail());
  fetchMock.mockReset();
  fetchMock.mockImplementation(async () => answer());
  vi.stubGlobal('fetch', fetchMock);
});

const renderCard = (rows = spending) =>
  render(
    <Providers>
      <SpendDonut
        spending={rows}
        categories={categories}
        totalPaise={14_490_00}
        period={november}
      />
    </Providers>,
  );

describe('SpendDonut', () => {
  it('draws the slices in the order of the list, which holds the same figures', () => {
    renderCard();
    expect(
      screen.getByRole('img', {
        name: 'Spending by category, ₹14,490 in all: Rent & Housing ₹12,000, Food & Dining ₹2,490',
      }),
    ).toBeInTheDocument();
    const rows = within(screen.getByRole('list', { name: 'Spending by category' })).getAllByRole(
      'button',
    );
    expect(rows.map((row) => row.textContent)).toEqual([
      'Rent & Housing₹12,00082.8%',
      'Food & Dining₹2,49017.2%',
    ]);
    const fills = [...document.querySelectorAll('svg[role=img] > g > path')].map((path) =>
      path.getAttribute('class'),
    );
    expect(fills).toEqual(['fill-cat-rent stroke-surface', 'fill-cat-food stroke-surface']);
    expect(screen.getByText('All spending')).toBeInTheDocument();
    expect(document.querySelector('svg[role=img] title')).toHaveTextContent(
      'Rent & Housing: ₹12,000, 82.8%',
    );
  });

  it('opens a category from its slice, and a second tap closes it', async () => {
    renderCard();
    const slice = document.querySelector('svg[role=img] path.fill-cat-food')!;
    await userEvent.click(slice);
    expect(await screen.findByRole('region', { name: 'Food & Dining details' })).toBeVisible();
    expect(document.querySelector('path.fill-cat-rent')?.parentElement).toHaveClass('opacity-35');
    await userEvent.click(slice);
    expect(screen.queryByRole('region', { name: 'Food & Dining details' })).not.toBeInTheDocument();
  });

  it('says when nothing was spent', () => {
    renderCard([]);
    expect(screen.getByText('No spending in this period')).toBeVisible();
    expect(screen.queryByRole('img')).not.toBeInTheDocument();
  });

  it('opens a category for the exact period, and closes back to its row', async () => {
    renderCard();
    const food = screen.getByRole('button', { name: /^Food & Dining/ });
    await userEvent.click(food);
    expect(food).toHaveAttribute('aria-pressed', 'true');
    const panel = await screen.findByRole('region', { name: 'Food & Dining details' });
    expect(
      await within(panel).findByText(
        '₹2,490 across 7 transactions, 17.2% of spending. Up ₹300 on October 2026.',
      ),
    ).toBeVisible();
    expect(within(panel).getByText('Chai stall')).toBeVisible();
    expect(within(panel).getByText('−₹60')).toBeVisible();
    expect(within(panel).getByText('Showing the newest 1 of 7.')).toBeVisible();
    const url = new URL(String(fetchMock.mock.calls[0]?.[0]), 'http://x');
    expect(url.pathname).toMatch(/\/wallet\/categories\/food$/);
    expect(Object.fromEntries(url.searchParams)).toEqual({ mode: 'month', m: '2026-11' });
    // The hole names the chosen category.
    expect(screen.getAllByText('Food & Dining').length).toBeGreaterThan(1);

    await userEvent.click(within(panel).getByRole('button', { name: 'Close category details' }));
    expect(screen.queryByRole('region', { name: 'Food & Dining details' })).not.toBeInTheDocument();
    expect(food).toHaveFocus();
    expect(food).toHaveAttribute('aria-pressed', 'false');
  });

  it.each([
    [-30_000, 'Down ₹300 on October 2026.'],
    [0, 'The same as October 2026.'],
  ])('describes a change of %i paise', async (change, text) => {
    answer = () => Response.json(detail({ change_paise: change }));
    renderCard();
    await userEvent.click(screen.getByRole('button', { name: /^Food & Dining/ }));
    expect(await screen.findByText(new RegExp(text))).toBeVisible();
  });

  it('says nothing about a change when there was no earlier spending', async () => {
    answer = () => Response.json(detail({ change_paise: null, transaction_count: 1 }));
    renderCard();
    await userEvent.click(screen.getByRole('button', { name: /^Food & Dining/ }));
    expect(
      await screen.findByText('₹2,490 across 1 transaction, 17.2% of spending.'),
    ).toBeVisible();
  });

  it('offers to try again when the category does not load', { timeout: 10_000 }, async () => {
    answer = () =>
      Response.json(
        { error: { code: 'INTERNAL', message: 'No', field_errors: {}, request_id: 'r' } },
        { status: 500 },
      );
    renderCard();
    await userEvent.click(screen.getByRole('button', { name: /^Food & Dining/ }));
    expect(
      await screen.findByText(
        "We couldn't load this category. Check your connection.",
        {},
        { timeout: 5000 },
      ),
    ).toBeVisible();
    answer = () => Response.json(detail());
    await userEvent.click(screen.getByRole('button', { name: 'Try again' }));
    expect(await screen.findByText('Chai stall')).toBeVisible();
  });

  it('closes when a refresh takes the chosen category away', async () => {
    const { rerender } = renderCard();
    await userEvent.click(screen.getByRole('button', { name: /^Food & Dining/ }));
    await screen.findByText('Chai stall');
    rerender(
      <Providers>
        <SpendDonut
          spending={spending.slice(0, 1)}
          categories={categories}
          totalPaise={12_000_00}
          period={november}
        />
      </Providers>,
    );
    expect(screen.queryByRole('region', { name: /details$/ })).not.toBeInTheDocument();
  });
});
