import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import type { AlertsOverview, CategoryDetails } from '@/api';
import { alert, alertsOverview } from '@/api/fixtures';
import { Providers } from '@/components/layout/Providers';
import { Toaster } from '@/components/ui/Toast';
import { dismissToast, toastStore } from '@/lib/toast';

import { AlertBadge, AlertBell, announceSaveAlerts, BudgetAlerts, CrossedBanner } from '.';

const router = vi.hoisted(() => ({ refresh: vi.fn(), replace: vi.fn(), push: vi.fn() }));
vi.mock('next/navigation', () => ({ useRouter: () => router, usePathname: () => '/budget' }));

const category = (id: string, name: string): CategoryDetails => ({
  id,
  name,
  type: 'expense',
  color_token: 'cat-food',
  icon: 'utensils',
  is_essential: false,
  takes_name: false,
});
const CATEGORIES = [
  category('food', 'Food & Dining'),
  category('shop', 'Shopping'),
  category('fuel', 'Fuel'),
];

const fetchMock = vi.fn<typeof fetch>();
let answer: (method: string, path: string, body: unknown) => Response;
beforeEach(() => {
  answer = (_method, path) => {
    if (path.endsWith('/categories')) return Response.json(CATEGORIES);
    return Response.json({});
  };
  fetchMock.mockReset();
  fetchMock.mockImplementation(async (input, init) =>
    answer(
      init?.method ?? 'GET',
      new URL(String(input), 'http://x').pathname,
      init?.body ? JSON.parse(String(init.body)) : undefined,
    ),
  );
  vi.stubGlobal('fetch', fetchMock);
  router.push.mockReset();
  toastStore.getSnapshot().forEach(({ id }) => dismissToast(id));
});

const titles = () => toastStore.getSnapshot().map(({ title }) => title);
const patches = () =>
  fetchMock.mock.calls
    .filter(([, init]) => init?.method === 'PATCH')
    .map(([, init]) => JSON.parse(String(init?.body)) as unknown);

const FOOD_OVER = alert({
  category_id: 'food',
  state: 'over',
  humorous: 'Food ate the budget.',
  serious: 'Food & Dining is over its budget.',
  budget_paise: 500_000,
  spent_paise: 560_000,
  left_paise: -60_000,
  used_percent: 112,
  is_over: true,
  months_over: 2,
  months_compared: 3,
});

const alertsView = (overview: AlertsOverview) => (
  <Providers>
    <BudgetAlerts overview={overview} categories={CATEGORIES} />
    <Toaster />
  </Providers>
);

describe('Budget alerts', () => {
  it('shows each state with its label, comment and figures', () => {
    render(
      alertsView(
        alertsOverview({
          alerts: [
            FOOD_OVER,
            alert({ category_id: 'shop', state: 'near', used_percent: 85 }),
            alert({ category_id: 'fuel', state: 'pace' }),
            alert({ state: 'repeat', months_over: 1, months_compared: 1 }),
          ],
        }),
      ),
    );
    const cards = screen.getAllByRole('listitem');
    expect(within(cards[0]!).getByRole('heading', { name: 'Food & Dining' })).toBeVisible();
    expect(within(cards[0]!).getByText('Budget crossed')).toBeVisible();
    expect(within(cards[0]!).getByText('Food ate the budget.')).toBeVisible();
    expect(
      within(cards[0]!).getByText(
        '₹5,600 of ₹5,000 · 112% · ₹600 over · over in 2 of the last 3 months',
      ),
    ).toBeVisible();
    expect(within(cards[1]!).getByText('Approaching limit')).toBeVisible();
    expect(within(cards[2]!).getByText('Ahead of pace')).toBeVisible();
    expect(within(cards[3]!).getByRole('heading', { name: 'Overall budget' })).toBeVisible();
    expect(within(cards[3]!).getByText('Repeatedly over')).toBeVisible();
    expect(within(cards[3]!).getByText(/· over last month$/)).toBeVisible();
  });

  it('says On track, and leaves out the history when no months were compared', () => {
    render(alertsView(alertsOverview({ alerts: [alert()] })));
    expect(screen.getByText('On track')).toBeVisible();
    expect(screen.getByText('₹25,000 of ₹40,000 · 63% · ₹15,000 left')).toBeVisible();
  });

  it('switches to plain comments at once, and saves the choice', async () => {
    answer = () => Response.json({ humour_enabled: false });
    render(alertsView(alertsOverview({ alerts: [FOOD_OVER] })));
    await userEvent.click(screen.getByRole('switch', { name: 'Funny comments' }));
    expect(screen.getByText('Food & Dining is over its budget.')).toBeVisible();
    await waitFor(() => expect(patches()).toEqual([{ humour_enabled: false }]));
    await waitFor(() => expect(titles()).toContain('Funny comments off'));
  });

  it('goes back to the saved tone if saving fails', async () => {
    answer = () =>
      Response.json(
        { error: { code: 'SERVER', message: 'No', field_errors: {}, request_id: 'r' } },
        { status: 500 },
      );
    render(alertsView(alertsOverview({ alerts: [FOOD_OVER] })));
    await userEvent.click(screen.getByRole('switch', { name: 'Funny comments' }));
    await waitFor(() => expect(screen.getByText('Food ate the budget.')).toBeVisible());
    expect(screen.getByRole('switch', { name: 'Funny comments' })).toBeChecked();
  });

  it('offers to turn alerts on when they are off', async () => {
    answer = () => Response.json({ alerts_enabled: true });
    render(alertsView(alertsOverview({ alerts_enabled: false, alerts: [FOOD_OVER] })));
    expect(screen.getByRole('heading', { name: 'Budget alerts are off' })).toBeVisible();
    expect(screen.queryByText('Food ate the budget.')).not.toBeInTheDocument();
    expect(screen.queryByRole('switch')).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole('button', { name: 'Turn alerts on' }));
    await waitFor(() => expect(patches()).toEqual([{ alerts_enabled: true }]));
    await waitFor(() => expect(titles()).toContain('Budget alerts on'));
  });

  it('says there is nothing to flag without budgets', () => {
    render(alertsView(alertsOverview()));
    expect(screen.getByText(/December 2026 has no budgets/)).toBeVisible();
  });
});

describe('The crossed banner', () => {
  const banner = (alerts: AlertsOverview) =>
    render(<CrossedBanner overview={alerts} categories={CATEGORIES} alertsHref="/budget#alerts" />);

  it('names one budget, with its comment and a link to the alerts', () => {
    banner(alertsOverview({ alerts: [FOOD_OVER] }));
    expect(screen.getByText('Food & Dining has crossed the limit in December 2026.')).toBeVisible();
    expect(screen.getByText(/Food ate the budget\./)).toBeVisible();
    expect(screen.getByRole('link', { name: 'See all alerts' })).toHaveAttribute(
      'href',
      '/budget#alerts',
    );
  });

  it('names two, then counts the rest', () => {
    const over = (id: string | null) => ({ ...FOOD_OVER, category_id: id });
    const { unmount } = render(
      <CrossedBanner
        overview={alertsOverview({ alerts: [over(null), over('shop')] })}
        categories={CATEGORIES}
        alertsHref="/budget"
      />,
    );
    expect(
      screen.getByText('Your overall budget and Shopping have crossed the limit in December 2026.'),
    ).toBeVisible();
    unmount();
    banner(alertsOverview({ alerts: [over('food'), over('shop'), over('fuel'), over(null)] }));
    expect(
      screen.getByText(
        'Food & Dining, Shopping and 2 more have crossed the limit in December 2026.',
      ),
    ).toBeVisible();
  });

  it('stays away when nothing is over, even a budget repeatedly over before', () => {
    const { container } = banner(
      alertsOverview({
        alerts: [alert({ category_id: 'food', state: 'repeat', used_percent: 85 })],
      }),
    );
    expect(container).toBeEmptyDOMElement();
  });

  it('stays away when alerts are off', () => {
    const { container } = banner(alertsOverview({ alerts_enabled: false, alerts: [FOOD_OVER] }));
    expect(container).toBeEmptyDOMElement();
  });
});

describe('The bell and the Budget badge', () => {
  const shell = () =>
    render(
      <Providers>
        <AlertBell />
        <span data-testid="badge" className="relative">
          <AlertBadge />
        </span>
      </Providers>,
    );

  it('counts what needs attention and lists it', async () => {
    answer = (_method, path) =>
      path.endsWith('/categories')
        ? Response.json(CATEGORIES)
        : Response.json(
            alertsOverview({
              attention_count: 1,
              alerts: [FOOD_OVER, alert({ category_id: 'shop' })],
            }),
          );
    shell();
    const bell = screen.getByRole('button', { name: 'Budget alerts' });
    await waitFor(() => expect(bell).toHaveAccessibleDescription('1 budget needs attention'));
    expect(screen.getByTestId('badge')).toHaveTextContent('1');
    await userEvent.click(bell);
    const list = screen.getByRole('dialog', { name: 'Budget alerts' });
    expect(within(list).getByText('Food & Dining')).toBeVisible();
    expect(within(list).getByText('Food ate the budget.')).toBeVisible();
    expect(within(list).queryByText('Shopping')).not.toBeInTheDocument();
    expect(within(list).getByRole('link', { name: 'See all on Budget' })).toHaveAttribute(
      'href',
      '/budget#alerts',
    );
  });

  it('shows no count when nothing needs attention', async () => {
    answer = (_method, path) =>
      path.endsWith('/categories')
        ? Response.json(CATEGORIES)
        : Response.json(alertsOverview({ alerts: [alert()] }));
    shell();
    await userEvent.click(screen.getByRole('button', { name: 'Budget alerts' }));
    expect(
      await screen.findByText('No alerts. They appear here when a budget is close to its limit.'),
    ).toBeVisible();
    expect(screen.getByTestId('badge')).toBeEmptyDOMElement();
  });

  it('says when alerts are off, with no count', async () => {
    answer = (_method, path) =>
      path.endsWith('/categories')
        ? Response.json(CATEGORIES)
        : Response.json(alertsOverview({ alerts_enabled: false }));
    shell();
    const bell = screen.getByRole('button', { name: 'Budget alerts' });
    await userEvent.click(bell);
    expect(await screen.findByText(/Budget alerts are off/)).toBeVisible();
    expect(screen.getByRole('link', { name: 'Settings' })).toHaveAttribute('href', '/settings');
    expect(bell).not.toHaveAccessibleDescription();
    expect(screen.getByTestId('badge')).toBeEmptyDOMElement();
  });

  it('says when the alerts could not load', async () => {
    answer = () => new Response(null, { status: 500 });
    shell();
    await userEvent.click(screen.getByRole('button', { name: 'Budget alerts' }));
    expect(
      await screen.findByText("We couldn't load your alerts.", {}, { timeout: 5000 }),
    ).toBeVisible();
    expect(screen.getByTestId('badge')).toBeEmptyDOMElement();
  });
});

describe('Alerts after a save', () => {
  const breach = (title: string, message: string) => ({
    category_id: 'food',
    state: 'over' as const,
    used_percent: 112,
    title,
    message,
  });
  const toasts = () => toastStore.getSnapshot();

  it('raises nothing when nothing was set off', () => {
    announceSaveAlerts({ breaches: [], large_expense: null }, vi.fn());
    expect(toasts()).toEqual([]);
  });

  it('raises one budget with its message and a way to the budget', () => {
    const seeBudget = vi.fn();
    announceSaveAlerts(
      { breaches: [breach('Food & Dining budget crossed', 'Food ate it.')], large_expense: null },
      seeBudget,
    );
    expect(toasts()).toMatchObject([
      {
        variant: 'warning',
        title: 'Food & Dining budget crossed',
        description: 'Food ate it.',
        action: { label: 'See budget' },
      },
    ]);
    toasts()[0]!.action!.onClick();
    expect(seeBudget).toHaveBeenCalled();
  });

  it('puts several budgets in one toast', () => {
    announceSaveAlerts(
      {
        breaches: [
          breach('Food & Dining budget crossed', 'Food ate it.'),
          breach('Overall budget at 92%', 'Close.'),
        ],
        large_expense: null,
      },
      vi.fn(),
    );
    expect(toasts()).toMatchObject([
      {
        title: '2 budgets need attention',
        description: 'Food ate it. Food & Dining budget crossed · Overall budget at 92%.',
      },
    ]);
  });

  it('raises a large expense on its own', () => {
    announceSaveAlerts(
      {
        breaches: [breach('Food & Dining budget crossed', 'Food ate it.')],
        large_expense: {
          amount_paise: 600_000,
          threshold_paise: 500_000,
          title: 'Large expense',
          message: '₹6,000 is a big one.',
        },
      },
      vi.fn(),
    );
    expect(toasts().map(({ title }) => title)).toEqual([
      'Food & Dining budget crossed',
      'Large expense',
    ]);
    expect(toasts()[1]).not.toHaveProperty('action');
  });
});
