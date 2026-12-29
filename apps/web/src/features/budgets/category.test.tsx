import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import type {
  AlertsOverview,
  BudgetVsActual,
  BudgetOverview,
  CategoryBudgetDetails,
  CategoryDetails,
  SpendingAverages,
  UsageDetails,
} from '@/api';
import { FieldMessage } from '@/api';
import { Providers } from '@/components/layout/Providers';
import { dismissToast, toastStore } from '@/lib/toast';

import { BudgetView } from '.';
import { alert, alertsOverview, vsActual } from '@/api/fixtures';

const router = vi.hoisted(() => ({ refresh: vi.fn(), replace: vi.fn(), push: vi.fn() }));
vi.mock('next/navigation', () => ({ useRouter: () => router }));

const category = (id: string, name: string, type: 'expense' | 'income' = 'expense') =>
  ({
    id,
    name,
    type,
    color_token: type === 'expense' ? `cat-${id}` : null,
    icon: 'utensils',
    is_essential: false,
    takes_name: false,
  }) satisfies CategoryDetails;
const CATEGORIES = [
  category('food', 'Food & Dining'),
  category('groc', 'Groceries'),
  category('shop', 'Shopping'),
  category('salary', 'Salary', 'income'),
];

const usage = (budget: number, spent: number): UsageDetails => ({
  budget_paise: budget,
  spent_paise: spent,
  left_paise: budget - spent,
  used_percent: Math.round((spent * 100) / budget),
  is_over: spent > budget,
});
const row = (
  id: string,
  amount: number,
  spent: number,
  budget = amount,
): CategoryBudgetDetails => ({
  category_id: id,
  amount_paise: amount,
  usage: usage(budget, spent),
});
const AVERAGES: SpendingAverages = {
  date_from: '2026-09-01',
  date_to: '2026-11-30',
  categories: [
    { category_id: 'food', average_paise: 480_000 },
    { category_id: 'groc', average_paise: 0 },
    { category_id: 'shop', average_paise: 250_000 },
  ],
};
const overview = (overrides: Partial<BudgetOverview> = {}): BudgetOverview => ({
  month: {
    month: '2026-12-01',
    date_to: '2026-12-24',
    is_partial: true,
    earlier_month: '2026-11-01',
    later_month: null,
  },
  settings: {
    overall_amount_paise: 4_000_000,
    overall_period: 'monthly',
    overall_start_date: '2026-10-01',
    category_period: 'monthly',
    category_budgets: [{ category_id: 'food', amount_paise: 500_000 }],
  },
  spent_paise: 2_500_000,
  overall: usage(4_000_000, 2_500_000),
  category_period: 'monthly',
  categories: [row('food', 500_000, 560_000)],
  allocation: { allocated_paise: 500_000, remaining_paise: 3_500_000, is_over_allocated: false },
  averages: AVERAGES,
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
let answer: (method: string, path: string, body: unknown) => Response;
const writes = () =>
  fetchMock.mock.calls
    .filter(([, init]) => init?.method && init.method !== 'GET')
    .map(([input, init]) => ({
      method: init?.method,
      path: new URL(String(input), 'http://x').pathname,
      body: init?.body ? (JSON.parse(String(init.body)) as unknown) : undefined,
    }));

beforeEach(() => {
  answer = (method, path, body) => {
    if (method === 'DELETE') return new Response(null, { status: 204 });
    if (path.endsWith('/category-period')) {
      return Response.json({
        ...overview().settings,
        ...(body as object),
        category_period: (body as { period: string }).period,
      });
    }
    return Response.json(overview().settings);
  };
  fetchMock.mockReset();
  fetchMock.mockImplementation(async (input, init) => {
    const path = new URL(String(input), 'http://x').pathname;
    return answer(
      init?.method ?? 'GET',
      path,
      init?.body ? JSON.parse(String(init.body)) : undefined,
    );
  });
  vi.stubGlobal('fetch', fetchMock);
  router.refresh.mockReset();
  router.replace.mockReset();
  toastStore.getSnapshot().forEach(({ id }) => dismissToast(id));
});

interface ViewOptions {
  tab?: 'overall' | 'category';
  addressMonth?: string;
  section?: 'alerts' | 'actual';
  alerts?: AlertsOverview;
  comparison?: BudgetVsActual;
}
const view = (
  details = overview(),
  {
    tab = 'category',
    addressMonth,
    section = 'alerts',
    alerts = alertsOverview(),
    comparison = vsActual(),
  }: ViewOptions = {},
) => (
  <Providers>
    <BudgetView
      overview={details}
      categories={CATEGORIES}
      alerts={alerts}
      vsActual={comparison}
      earliestDate="2026-09-01"
      address={{ month: addressMonth, tab, view: section }}
    />
  </Providers>
);
const rows = () => within(screen.getByRole('table')).getAllByRole('row').slice(1);

describe('Category-wise budgets', () => {
  it('shows each budget against its spending', () => {
    render(
      view(
        overview({
          categories: [row('food', 500_000, 560_000), row('shop', 1_000_000, 250_000)],
          allocation: {
            allocated_paise: 1_500_000,
            remaining_paise: 2_500_000,
            is_over_allocated: false,
          },
        }),
      ),
    );
    const [food, shop] = rows();
    expect(within(food!).getByText('Food & Dining')).toBeVisible();
    expect(within(food!).getByText('₹5,000')).toBeVisible();
    expect(within(food!).getByText('₹5,600')).toBeVisible();
    expect(within(food!).getByText('₹600 over')).toHaveClass('text-expense');
    expect(within(food!).getByText('112%')).toHaveClass('text-expense');
    expect(within(shop!).getByText('₹7,500 left')).not.toHaveClass('text-expense');
    expect(within(shop!).getByText('25%')).toBeVisible();
    expect(
      screen.getByText(
        '₹15,000 allocated to categories out of your ₹40,000 overall budget for December 2026. The remaining ₹25,000 covers rent and categories without their own budget.',
      ),
    ).toBeVisible();
  });

  it('shows a weekly amount with what it comes to this month', () => {
    render(
      view(
        overview({
          category_period: 'weekly',
          categories: [row('food', 100_000, 120_000, 442_857)],
        }),
      ),
    );
    expect(screen.getByRole('columnheader', { name: 'Budget / week' })).toBeVisible();
    expect(within(rows()[0]!).getByText('₹1,000')).toBeVisible();
    expect(within(rows()[0]!).getByText('₹4,428.57 this month')).toBeVisible();
  });

  it.each([
    [
      { allocated_paise: 4_500_000, remaining_paise: -500_000, is_over_allocated: true },
      'Category budgets add up to more than your overall budget.',
    ],
    [
      { allocated_paise: 4_000_000, remaining_paise: 0, is_over_allocated: false },
      'Nothing is left for rent and categories without their own budget.',
    ],
  ])('says what the categories add up to', (allocation, text) => {
    render(view(overview({ allocation })));
    expect(screen.getByText(text, { exact: false })).toBeVisible();
  });

  it('says when there is no overall budget to compare with', () => {
    render(
      view(
        overview({
          overall: null,
          allocation: { allocated_paise: 500_000, remaining_paise: null, is_over_allocated: false },
        }),
      ),
    );
    expect(
      screen.getByText(
        '₹5,000 allocated to categories for December 2026, which has no overall budget.',
      ),
    ).toBeVisible();
  });

  it('adds a budget for a category without one, and tells what was spent before', async () => {
    render(view());
    await userEvent.click(screen.getByRole('button', { name: 'Add category budget' }));
    const dialog = screen.getByRole('dialog', { name: 'Add category budget' });
    const choose = within(dialog).getByLabelText('Category');
    expect(
      within(choose)
        .getAllByRole('option')
        .map((option) => option.textContent),
    ).toEqual(['Choose a category', 'Groceries', 'Shopping']);
    // Nothing chosen: both fields are asked for.
    await userEvent.click(within(dialog).getByRole('button', { name: 'Add budget' }));
    expect(await within(dialog).findByText(FieldMessage.CATEGORY_MISSING)).toBeVisible();
    expect(within(dialog).getByText(FieldMessage.AMOUNT_MISSING)).toBeVisible();

    await userEvent.selectOptions(choose, 'shop');
    expect(
      within(dialog).getByText('You spent about ₹2,500 a month on Shopping over Sep–Nov 2026.'),
    ).toBeVisible();
    await userEvent.selectOptions(choose, 'groc');
    expect(
      within(dialog).getByText('You spent nothing on Groceries over Sep–Nov 2026.'),
    ).toBeVisible();
    await userEvent.type(within(dialog).getByLabelText('Amount a month'), '6,000');
    await userEvent.click(within(dialog).getByRole('button', { name: 'Add budget' }));
    await waitFor(() => expect(writes()).toHaveLength(1));
    expect(writes()[0]).toEqual({
      method: 'PUT',
      path: '/api/v1/budgets/categories/groc',
      body: { amount: '6,000' },
    });
    expect(await screen.findByText('Category budget added')).toBeVisible();
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull());
    expect(router.refresh).toHaveBeenCalled();
  });

  it('hides what was spent before when there is no whole month yet', async () => {
    render(view(overview({ averages: null })));
    await userEvent.click(screen.getByRole('button', { name: 'Add category budget' }));
    await userEvent.selectOptions(screen.getByLabelText('Category'), 'shop');
    expect(screen.queryByText(/You spent/)).toBeNull();
  });

  it('shows the API’s message for an amount beside the field', async () => {
    answer = () =>
      Response.json(
        {
          error: {
            code: 'VALIDATION_FAILED',
            message: 'Check the highlighted fields.',
            field_errors: { amount: FieldMessage.AMOUNT_NOT_POSITIVE },
          },
        },
        { status: 422 },
      );
    render(view());
    await userEvent.click(screen.getByRole('button', { name: 'Edit Food & Dining budget' }));
    const dialog = screen.getByRole('dialog', { name: 'Edit Food & Dining budget' });
    expect(within(dialog).getByLabelText('Category')).toBeDisabled();
    const amount = within(dialog).getByLabelText('Amount a month');
    expect(amount).toHaveValue('5000');
    await userEvent.clear(amount);
    await userEvent.type(amount, '0');
    await userEvent.click(within(dialog).getByRole('button', { name: 'Save changes' }));
    expect(await within(dialog).findByText(FieldMessage.AMOUNT_NOT_POSITIVE)).toBeVisible();
    expect(writes()[0]).toEqual({
      method: 'PUT',
      path: '/api/v1/budgets/categories/food',
      body: { amount: '0' },
    });
  });

  it('removes a budget after asking', async () => {
    render(view());
    await userEvent.click(screen.getByRole('button', { name: 'Remove Food & Dining budget' }));
    const dialog = screen.getByRole('alertdialog', { name: 'Remove the Food & Dining budget?' });
    expect(
      within(dialog).getByText(
        'From this month, Food & Dining has no budget of its own. Earlier months keep theirs.',
      ),
    ).toBeVisible();
    await userEvent.click(within(dialog).getByRole('button', { name: 'Remove' }));
    await waitFor(() => expect(writes()).toHaveLength(1));
    expect(writes()[0]).toMatchObject({
      method: 'DELETE',
      path: '/api/v1/budgets/categories/food',
    });
    expect(await screen.findByText('Category budget removed')).toBeVisible();
    await waitFor(() => expect(screen.queryByRole('alertdialog')).toBeNull());
  });

  it('closes quietly when another device removed the budget first', async () => {
    answer = () =>
      Response.json(
        { error: { code: 'NOT_FOUND', message: 'That was not found.' } },
        { status: 404 },
      );
    render(view());
    await userEvent.click(screen.getByRole('button', { name: 'Remove Food & Dining budget' }));
    await userEvent.click(screen.getByRole('button', { name: 'Remove' }));
    expect(await screen.findByText('That budget was already removed')).toBeVisible();
    await waitFor(() => expect(screen.queryByRole('alertdialog')).toBeNull());
    expect(router.refresh).toHaveBeenCalled();
  });

  it('saves the period as soon as it changes', async () => {
    render(view());
    const period = screen.getByLabelText('Budget period');
    await userEvent.selectOptions(period, 'weekly');
    await waitFor(() => expect(writes()).toHaveLength(1));
    expect(writes()[0]).toEqual({
      method: 'PUT',
      path: '/api/v1/budgets/category-period',
      body: { period: 'weekly' },
    });
    expect(
      await screen.findByText('Category budgets are now weekly. Each amount stays the same.'),
    ).toBeVisible();
  });

  it('puts the period back if saving it fails', async () => {
    answer = () =>
      Response.json(
        { error: { code: 'INTERNAL', message: 'Something went wrong.' } },
        { status: 500 },
      );
    render(view());
    const period = screen.getByLabelText('Budget period');
    await userEvent.selectOptions(period, 'weekly');
    expect(await screen.findByText('Something went wrong.')).toBeVisible();
    await waitFor(() => expect(period).toHaveValue('monthly'));
  });

  it('offers no Add when every expense category has a budget', () => {
    render(
      view(
        overview({
          settings: {
            ...overview().settings,
            category_budgets: ['food', 'groc', 'shop'].map((id) => ({
              category_id: id,
              amount_paise: 100_000,
            })),
          },
        }),
      ),
    );
    expect(screen.getByRole('button', { name: 'Add category budget' })).toBeDisabled();
  });

  it('invites a first category budget', async () => {
    render(
      view(
        overview({
          categories: [],
          settings: { ...overview().settings, category_budgets: [] },
          allocation: { allocated_paise: 0, remaining_paise: 4_000_000, is_over_allocated: false },
        }),
      ),
    );
    expect(screen.getByRole('heading', { name: 'No category budgets yet' })).toBeVisible();
    const buttons = screen.getAllByRole('button', { name: 'Add category budget' });
    await userEvent.click(buttons.at(-1)!);
    expect(screen.getByRole('dialog', { name: 'Add category budget' })).toBeVisible();
  });

  it('shows an earlier month without changes, with a way back that keeps the tab', () => {
    render(view(overview({ month: NOVEMBER })));
    expect(screen.queryByRole('button', { name: 'Add category budget' })).toBeNull();
    expect(screen.queryByLabelText('Budget period')).toBeNull();
    expect(screen.queryByRole('button', { name: /^Edit / })).toBeNull();
    expect(screen.queryByRole('columnheader', { name: 'Actions' })).toBeNull();
    expect(screen.getByRole('link', { name: 'Go to this month' })).toHaveAttribute(
      'href',
      '/budget?tab=category',
    );
    expect(screen.getByRole('link', { name: 'Next month' })).toHaveAttribute(
      'href',
      '/budget?tab=category&month=2026-12',
    );
  });

  it('says an earlier month had no category budgets', () => {
    render(view(overview({ month: NOVEMBER, categories: [] })));
    expect(screen.getByText('November 2026 had no category budgets.')).toBeVisible();
  });

  it('keeps the tab in the address when switching', async () => {
    render(view(overview({ month: NOVEMBER }), { addressMonth: '2026-11' }));
    await userEvent.click(screen.getByRole('tab', { name: 'Overall' }));
    expect(router.replace).toHaveBeenCalledWith('/budget?month=2026-11', { scroll: false });
    expect(screen.getByRole('region', { name: 'November 2026 at a glance' })).toBeVisible();
    await userEvent.click(screen.getByRole('tab', { name: 'Category-wise' }));
    expect(router.replace).toHaveBeenLastCalledWith('/budget?tab=category&month=2026-11', {
      scroll: false,
    });
  });

  it('keeps the month as the address has it, even the current one', async () => {
    render(view(overview(), { addressMonth: '2026-12' }));
    await userEvent.click(screen.getByRole('tab', { name: 'Overall' }));
    expect(router.replace).toHaveBeenCalledWith('/budget?month=2026-12', { scroll: false });
  });

  it('follows the address when it changes the tab', () => {
    const { rerender } = render(view());
    expect(screen.getByRole('tab', { name: 'Category-wise' })).toHaveAttribute(
      'aria-selected',
      'true',
    );
    // Such as the sidebar's link to Budget, which keeps the page.
    rerender(view(overview(), { tab: 'overall' }));
    expect(screen.getByRole('tab', { name: 'Overall' })).toHaveAttribute('aria-selected', 'true');
  });

  it('puts the focus back on the row after editing it', async () => {
    render(view());
    const edit = screen.getByRole('button', { name: 'Edit Food & Dining budget' });
    await userEvent.click(edit);
    await userEvent.keyboard('{Escape}');
    await waitFor(() => expect(edit).toHaveFocus());

    await userEvent.click(edit);
    await userEvent.click(screen.getByRole('button', { name: 'Save changes' }));
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull());
    await waitFor(() => expect(edit).toHaveFocus());

    await userEvent.click(screen.getByRole('button', { name: 'Add category budget' }));
    await userEvent.keyboard('{Escape}');
    await waitFor(() =>
      expect(screen.getByRole('button', { name: 'Add category budget' })).toHaveFocus(),
    );
  });

  it('keeps the focus on the period while it saves', async () => {
    render(view());
    const period = screen.getByLabelText('Budget period');
    await userEvent.selectOptions(period, 'weekly');
    expect(period).toHaveFocus();
    await waitFor(() => expect(writes()).toHaveLength(1));
    expect(period).toHaveFocus();
  });
});

describe('Alerts on the Budget page', () => {
  const FOOD_NEAR = alert({ category_id: 'food', state: 'near', used_percent: 85 });

  it('turns a bar amber, with an icon, where an alert says the budget is close', () => {
    render(
      view(
        overview({ categories: [row('food', 500_000, 425_000), row('shop', 1_000_000, 900_000)] }),
        {
          alerts: alertsOverview({ alerts: [FOOD_NEAR] }),
        },
      ),
    );
    const [food, shop] = rows();
    expect(within(food!).getByRole('img', { name: 'Close to the limit' })).toBeVisible();
    expect(within(food!).getByText('85%')).toHaveClass('text-warning');
    expect(
      within(shop!).queryByRole('img', { name: 'Close to the limit' }),
    ).not.toBeInTheDocument();
  });

  it('keeps bars plain when alerts are off', () => {
    render(
      view(overview({ categories: [row('food', 500_000, 425_000)] }), {
        alerts: alertsOverview({ alerts_enabled: false, alerts: [FOOD_NEAR] }),
      }),
    );
    expect(within(rows()[0]!).queryByRole('img')).not.toBeInTheDocument();
  });

  it('shows the red banner when a budget is over', () => {
    render(
      view(overview(), {
        alerts: alertsOverview({
          alerts: [alert({ category_id: 'food', state: 'over', is_over: true, used_percent: 112 })],
        }),
      }),
    );
    expect(screen.getByText('Food & Dining has crossed the limit in December 2026.')).toBeVisible();
    expect(screen.getByRole('link', { name: 'See all alerts' })).toHaveAttribute(
      'href',
      '/budget?tab=category#alerts',
    );
  });
});

describe('Budget vs actual', () => {
  const month = (first: string, budget: number | null, spent: number, isPartial = false) => ({
    month: first,
    is_partial: isPartial,
    spent_paise: spent,
    overall: budget === null ? null : usage(budget, spent),
  });
  const MONTHS = [
    month('2026-10-01', null, 1_200_000),
    month('2026-11-01', 4_000_000, 4_500_000),
    month('2026-12-01', 4_000_000, 2_500_000, true),
  ];

  it('keeps the lower tab in the address, and when stepping months', async () => {
    render(
      view(overview({ month: NOVEMBER }), {
        tab: 'overall',
        addressMonth: '2026-11',
        section: 'actual',
      }),
    );
    expect(screen.getByRole('link', { name: 'Next month' })).toHaveAttribute(
      'href',
      '/budget?view=actual&month=2026-12',
    );
    await userEvent.click(screen.getByRole('tab', { name: 'Budget alerts' }));
    expect(router.replace).toHaveBeenLastCalledWith('/budget?month=2026-11', { scroll: false });
  });

  it('keeps both tabs when they are chosen quickly, one after the other', async () => {
    render(view(overview(), { tab: 'overall' }));
    await userEvent.click(screen.getByRole('tab', { name: 'Category-wise' }));
    await userEvent.click(screen.getByRole('tab', { name: 'Budget vs actual' }));
    // The address has not caught up with either; the second link keeps the first choice.
    expect(router.replace).toHaveBeenLastCalledWith('/budget?tab=category&view=actual', {
      scroll: false,
    });
    expect(
      screen.getByRole('heading', { name: 'Budget vs actual by category · December 2026' }),
    ).toBeVisible();
  });

  it('shows each month against its budget, with figures in words', async () => {
    render(
      view(overview(), {
        tab: 'overall',
        section: 'actual',
        comparison: vsActual({ months: MONTHS }),
      }),
    );
    expect(screen.getByRole('heading', { name: 'Budget vs actual by month' })).toBeVisible();
    const bars = within(screen.getByRole('group', { name: 'Budget and spending by month' }));
    expect(
      bars.getByRole('button', { name: 'October 2026: no overall budget, spent ₹12,000' }),
    ).toBeVisible();
    const december = bars.getByRole('button', {
      name: 'December 2026 (to date): budget ₹40,000, spent ₹25,000, 63%, ₹15,000 left',
    });
    expect(december).toHaveAttribute('aria-current', 'date');
    // The chosen month's figures show first; another bar's on focus or a tap.
    expect(screen.getByText(/^December 2026 \(to date\): budget/)).toBeVisible();
    await userEvent.click(bars.getByRole('button', { name: /^November 2026/ }));
    expect(
      screen.getByText('November 2026: budget ₹40,000, spent ₹45,000, 113%, ₹5,000 over'),
    ).toBeVisible();
    expect(screen.getByText('* This month so far.')).toBeVisible();
  });

  it('compares category budgets on the Category-wise tab', () => {
    render(
      view(overview(), {
        section: 'actual',
        comparison: vsActual({
          categories: [row('food', 500_000, 560_000), row('shop', 1_000_000, 250_000)],
        }),
      }),
    );
    expect(
      screen.getByRole('heading', { name: 'Budget vs actual by category · December 2026' }),
    ).toBeVisible();
    expect(screen.getByText('₹5,600 · 112% · ₹600 over')).toHaveClass('text-expense');
    expect(screen.getByText('Plan ₹10,000')).toBeVisible();
  });

  it('asks for category budgets when there are none to compare', () => {
    render(view(overview(), { section: 'actual' }));
    expect(
      screen.getByText('Add category budgets to compare them with your spending.'),
    ).toBeVisible();
  });
});
