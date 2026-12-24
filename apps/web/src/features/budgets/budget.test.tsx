import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import type { BudgetOverview, BudgetSettingsDetails, UsageDetails } from '@/api';
import { FieldMessage } from '@/api';
import { Providers } from '@/components/layout/Providers';
import { dismissToast, toastStore } from '@/lib/toast';

import { BudgetView } from '.';
import { alertsOverview, vsActual } from '@/api/fixtures';

const router = vi.hoisted(() => ({ refresh: vi.fn(), replace: vi.fn(), push: vi.fn() }));
vi.mock('next/navigation', () => ({ useRouter: () => router }));

const settings = (overrides: Partial<BudgetSettingsDetails> = {}): BudgetSettingsDetails => ({
  overall_amount_paise: 4_000_000,
  overall_period: 'monthly',
  overall_start_date: '2026-10-01',
  category_period: 'monthly',
  category_budgets: [],
  ...overrides,
});
const usage = (overrides: Partial<UsageDetails> = {}): UsageDetails => ({
  budget_paise: 4_000_000,
  spent_paise: 2_500_000,
  left_paise: 1_500_000,
  used_percent: 63,
  is_over: false,
  ...overrides,
});
const overview = (overrides: Partial<BudgetOverview> = {}): BudgetOverview => ({
  month: {
    month: '2026-12-01',
    date_to: '2026-12-24',
    is_partial: true,
    earlier_month: '2026-11-01',
    later_month: null,
  },
  settings: settings(),
  spent_paise: 2_500_000,
  overall: usage(),
  category_period: 'monthly',
  categories: [],
  allocation: { allocated_paise: 0, remaining_paise: 4_000_000, is_over_allocated: false },
  averages: null,
  ...overrides,
});
const NOVEMBER = {
  month: '2026-11-01',
  date_to: '2026-11-30',
  is_partial: false,
  earlier_month: '2026-10-01',
  later_month: '2026-12-01',
};

const fetchMock = vi.fn<typeof fetch>();
let onSave: (body: unknown) => Response;
const puts = () =>
  fetchMock.mock.calls
    .filter(([, init]) => init?.method === 'PUT')
    .map(([input, init]) => ({
      path: new URL(String(input), 'http://x').pathname,
      body: JSON.parse(String(init?.body)) as unknown,
    }));

beforeEach(() => {
  onSave = (body) => {
    const sent = body as { amount: string; period: 'monthly' | 'weekly'; start_date: string };
    return Response.json(
      settings({
        overall_amount_paise: Number(sent.amount.replaceAll(',', '')) * 100,
        overall_period: sent.period,
        overall_start_date: sent.start_date,
      }),
    );
  };
  fetchMock.mockReset();
  fetchMock.mockImplementation(async (_input, init) => {
    if (init?.method === 'PUT') return onSave(JSON.parse(String(init.body)));
    throw new Error('No answer');
  });
  vi.stubGlobal('fetch', fetchMock);
  router.refresh.mockReset();
  toastStore.getSnapshot().forEach(({ id }) => dismissToast(id));
});

const view = (details = overview()) => (
  <Providers>
    <BudgetView
      overview={details}
      alerts={alertsOverview()}
      vsActual={vsActual()}
      categories={[]}
      earliestDate="2026-09-01"
      address={{ tab: 'overall', view: 'alerts' }}
    />
  </Providers>
);
const field = (label: string) => screen.getByLabelText(label);
const kpis = () => within(screen.getByRole('region', { name: 'December 2026 at a glance' }));

describe('BudgetView', () => {
  it('fills the form with the saved budget and shows the month at a glance', () => {
    render(view());
    expect(field('Amount')).toHaveValue('40000');
    expect(field('Period')).toHaveValue('monthly');
    expect(field('Start date')).toHaveValue('2026-10-01');
    expect(field('Start date')).toHaveAttribute('min', '2026-09-01');
    expect(field('Start date')).not.toHaveAttribute('max');
    expect(kpis().getByRole('heading', { name: 'Budget' })).toBeVisible();
    expect(kpis().getByText('₹40,000')).toBeVisible();
    expect(kpis().getByText('₹25,000')).toBeVisible();
    expect(kpis().getByRole('heading', { name: 'Left' })).toBeVisible();
    expect(kpis().getByText('₹15,000')).not.toHaveClass('text-expense');
    expect(
      screen.getByText('Changes apply from this month. Earlier months keep the budget they had.'),
    ).toBeVisible();
  });

  it('saves the typed budget, says so and refreshes the page', async () => {
    render(view());
    await userEvent.clear(field('Amount'));
    await userEvent.type(field('Amount'), '45,000');
    await userEvent.selectOptions(field('Period'), 'weekly');
    await userEvent.click(screen.getByRole('button', { name: 'Save budget' }));
    await waitFor(() => expect(puts()).toHaveLength(1));
    expect(puts()[0]).toEqual({
      path: '/api/v1/budgets/overall',
      body: { amount: '45,000', period: 'weekly', start_date: '2026-10-01' },
    });
    expect(await screen.findByText('Overall budget saved')).toBeVisible();
    await waitFor(() => expect(router.refresh).toHaveBeenCalled());
    // As saved, so the next refresh can replace it.
    await waitFor(() => expect(field('Amount')).toHaveValue('45000'));
  });

  it('starts a first budget on the first of this month', async () => {
    render(
      view(
        overview({
          settings: settings({ overall_amount_paise: null, overall_start_date: null }),
          overall: null,
        }),
      ),
    );
    expect(field('Amount')).toHaveValue('');
    expect(field('Period')).toHaveValue('monthly');
    expect(field('Start date')).toHaveValue('2026-12-01');
    expect(
      screen.getByText(
        'Your budget counts from its start date, even if that is in an earlier month.',
      ),
    ).toBeVisible();
    expect(kpis().getByText('None')).toBeVisible();
    expect(kpis().getByText('₹25,000')).toBeVisible();
    expect(kpis().queryByRole('heading', { name: 'Left' })).toBeNull();
    // An empty amount is caught before sending.
    await userEvent.click(screen.getByRole('button', { name: 'Save budget' }));
    expect(await screen.findByText(FieldMessage.AMOUNT_MISSING)).toBeVisible();
    expect(puts()).toEqual([]);
  });

  it('shows what the API says about a field beside it', async () => {
    onSave = () =>
      Response.json(
        {
          error: {
            code: 'VALIDATION_FAILED',
            message: 'Check the highlighted fields.',
            field_errors: { start_date: FieldMessage.DATE_TOO_EARLY },
          },
        },
        { status: 422 },
      );
    render(view());
    await userEvent.click(screen.getByRole('button', { name: 'Save budget' }));
    expect(await screen.findByText(FieldMessage.DATE_TOO_EARLY)).toBeVisible();
    expect(field('Start date')).toHaveAttribute('aria-invalid', 'true');
  });

  it('shows the amount over budget in red', () => {
    render(
      view(
        overview({
          spent_paise: 4_600_000,
          overall: usage({
            spent_paise: 4_600_000,
            left_paise: -600_000,
            used_percent: 115,
            is_over: true,
          }),
        }),
      ),
    );
    expect(kpis().getByRole('heading', { name: 'Over' })).toBeVisible();
    expect(kpis().getByText('₹6,000')).toHaveClass('text-expense');
    expect(kpis().queryByRole('heading', { name: 'Left' })).toBeNull();
  });

  it('says when a budget planned ahead starts', () => {
    render(view(overview({ settings: settings({ overall_start_date: '2027-01-01' }) })));
    expect(
      screen.getByText(
        'Your new budget starts on 01 Jan 2027. Until then, the earlier one applies.',
      ),
    ).toBeVisible();
  });

  it('says when a first budget planned ahead starts', () => {
    render(
      view(overview({ settings: settings({ overall_start_date: '2027-01-15' }), overall: null })),
    );
    expect(
      screen.getByText('Your budget starts on 15 Jan 2027. This month has none.'),
    ).toBeVisible();
  });

  it('keeps what is being typed when a save from another device arrives', async () => {
    const { rerender } = render(view());
    await userEvent.clear(field('Amount'));
    await userEvent.type(field('Amount'), '50,000');
    rerender(
      view(
        overview({
          settings: settings({ overall_amount_paise: 3_000_000, overall_period: 'weekly' }),
        }),
      ),
    );
    expect(field('Amount')).toHaveValue('50,000');
    expect(field('Period')).toHaveValue('weekly');
  });

  it('shows an earlier month without a form, with a way back to this month', () => {
    render(
      view(
        overview({
          month: NOVEMBER,
          overall: usage({ budget_paise: 3_500_000, left_paise: 1_000_000 }),
        }),
      ),
    );
    expect(screen.queryByRole('form')).toBeNull();
    expect(screen.queryByLabelText('Amount')).toBeNull();
    expect(screen.getByRole('heading', { name: 'November 2026 is view-only' })).toBeVisible();
    expect(screen.getByRole('link', { name: 'Go to this month' })).toHaveAttribute(
      'href',
      '/budget',
    );
    const glance = within(screen.getByRole('region', { name: 'November 2026 at a glance' }));
    expect(glance.getByText('₹35,000')).toBeVisible();
  });

  it('says an earlier month had no budget', async () => {
    render(view(overview({ month: NOVEMBER, overall: null })));
    const glance = within(screen.getByRole('region', { name: 'November 2026 at a glance' }));
    expect(glance.getByText('None')).toBeVisible();
    await userEvent.click(glance.getByRole('button', { name: 'About Budget' }));
    expect(await screen.findAllByText('November 2026 had no overall budget.')).not.toHaveLength(0);
  });

  it('steps between months, and no further than this one', () => {
    const { rerender } = render(view());
    expect(screen.getByRole('link', { name: 'Previous month' })).toHaveAttribute(
      'href',
      '/budget?month=2026-11',
    );
    expect(screen.getByRole('button', { name: 'Next month' })).toBeDisabled();
    rerender(
      view(
        overview({
          month: {
            ...NOVEMBER,
            month: '2026-09-01',
            earlier_month: null,
            later_month: '2026-10-01',
          },
        }),
      ),
    );
    expect(screen.getByRole('button', { name: 'Previous month' })).toBeDisabled();
    expect(screen.getByRole('link', { name: 'Next month' })).toHaveAttribute(
      'href',
      '/budget?month=2026-10',
    );
  });
});
