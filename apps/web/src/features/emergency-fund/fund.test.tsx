import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';

import type { EmergencyFundDetails, FundResultDetails } from '@/api';
import { Providers } from '@/components/layout/Providers';
import { dismissToast, toastStore } from '@/lib/toast';

import { EmergencyFundCard } from '.';

const router = vi.hoisted(() => ({ refresh: vi.fn(), replace: vi.fn() }));
vi.mock('next/navigation', () => ({ useRouter: () => router }));

const result = (overrides: Partial<FundResultDetails> = {}): FundResultDetails => ({
  target_paise: 15_000_000,
  coverage_tenths: 20,
  still_needed_paise: 10_000_000,
  months_to_goal: 20,
  goal: 'month',
  goal_month: '2028-08-01',
  status: 'below_3_months',
  ...overrides,
});
const fund = (overrides: Partial<EmergencyFundDetails> = {}): EmergencyFundDetails => ({
  essentials_paise: 2_500_000,
  target_months: 6,
  current_savings_paise: 5_000_000,
  monthly_contribution_paise: 500_000,
  result: result(),
  ...overrides,
});

const fetchMock = vi.fn<typeof fetch>();
let onSave: (body: unknown) => Response;
let suggestion: () => Response;
const puts = () =>
  fetchMock.mock.calls
    .filter(([, init]) => init?.method === 'PUT')
    .map(([, init]) => JSON.parse(String(init?.body)) as unknown);

beforeEach(() => {
  onSave = () => Response.json(fund({ result: result({ coverage_tenths: 24 }) }));
  suggestion = () =>
    Response.json({ essentials_paise: 2_150_000, date_from: '2026-09-01', date_to: '2026-11-30' });
  fetchMock.mockReset();
  fetchMock.mockImplementation(async (input, init) => {
    const { pathname } = new URL(String(input), 'http://x');
    if (init?.method === 'PUT') return onSave(JSON.parse(String(init.body)));
    if (pathname.endsWith('/suggested-essentials')) return suggestion();
    throw new Error(`No answer for ${pathname}`);
  });
  vi.stubGlobal('fetch', fetchMock);
  toastStore.getSnapshot().forEach(({ id }) => dismissToast(id));
});

const renderCard = (details = fund()) =>
  render(
    <Providers>
      <EmergencyFundCard fund={details} />
    </Providers>,
  );
const field = (label: string) => screen.getByLabelText(label);
// Longer than the 600 ms the card waits before saving.
const settled = { timeout: 2_000 };

describe('EmergencyFundCard', () => {
  it('shows the saved inputs and the API result', () => {
    renderCard();
    expect(field('Monthly essentials')).toHaveValue('25000');
    expect(field('Target months')).toHaveValue('6');
    expect(field('Current savings')).toHaveValue('50000');
    expect(field('Monthly contribution')).toHaveValue('5000');
    expect(screen.getByRole('img', { name: '2.0 of 6 months covered' })).toBeInTheDocument();
    expect(screen.getByText('₹1,50,000')).toBeVisible();
    expect(screen.getByText('₹1,00,000')).toHaveClass('text-expense');
    expect(screen.getByText('Aug 2028')).toBeVisible();
    expect(screen.getByText('Below 3 months')).toBeVisible();
  });

  it.each([
    ['fully_covered', 'Fully covered', 'reached', null, 'Reached'],
    ['building_well', 'Building well', 'month', '2027-03-01', 'Mar 2027'],
    ['below_3_months', 'Below 3 months', 'never', null, '—'],
  ] as const)('shows %s and its goal', (status, chip, goal, goalMonth, text) => {
    renderCard(fund({ result: result({ status, goal, goal_month: goalMonth }) }));
    expect(screen.getByText(chip)).toBeVisible();
    expect(screen.getByText(text)).toBeVisible();
  });

  it('saves what was typed once typing stops, and shows the new result', async () => {
    renderCard();
    expect(puts()).toEqual([]);
    await userEvent.clear(field('Current savings'));
    await userEvent.type(field('Current savings'), '60,000');
    await waitFor(() => expect(puts()).toHaveLength(1), settled);
    expect(puts()[0]).toEqual({
      essentials: '25000',
      target_months: 6,
      current_savings: '60,000',
      monthly_contribution: '5000',
    });
    expect(await screen.findByRole('img', { name: '2.4 of 6 months covered' })).toBeVisible();
    // Nothing more to save.
    await new Promise((resolve) => setTimeout(resolve, 800));
    expect(puts()).toHaveLength(1);
  });

  it('saves at once when a field is left, and only once', async () => {
    renderCard();
    await userEvent.selectOptions(field('Target months'), '9');
    fireEvent.blur(field('Target months'));
    await waitFor(() => expect(puts()).toHaveLength(1));
    expect(puts()[0]).toMatchObject({ target_months: 9 });
    await new Promise((resolve) => setTimeout(resolve, 800));
    expect(puts()).toHaveLength(1);
  });

  it('asks for an amount rather than saving an empty field', async () => {
    renderCard();
    await userEvent.clear(field('Monthly contribution'));
    expect(await screen.findByText('Enter an amount.', {}, settled)).toBeVisible();
    expect(puts()).toEqual([]);
  });

  it("shows the API's message under the field it refuses", async () => {
    onSave = () =>
      Response.json(
        {
          error: {
            code: 'VALIDATION_FAILED',
            message: 'Check.',
            field_errors: { current_savings: 'Enter an amount like 450 or 450.50.' },
            request_id: 'r',
          },
        },
        { status: 422 },
      );
    renderCard();
    await userEvent.clear(field('Current savings'));
    await userEvent.type(field('Current savings'), 'abc');
    expect(
      await screen.findByText('Enter an amount like 450 or 450.50.', {}, settled),
    ).toBeVisible();
    expect(field('Current savings')).toHaveAttribute('aria-invalid', 'true');
  });

  it('says when a save failed, and tries again when a field is left', async () => {
    onSave = () =>
      Response.json(
        { error: { code: 'INTERNAL', message: 'No', field_errors: {}, request_id: 'r' } },
        { status: 500 },
      );
    renderCard();
    await userEvent.type(field('Monthly contribution'), '0');
    expect(await screen.findByText('Not saved', {}, settled)).toBeVisible();
    expect(puts()).toHaveLength(1);
    onSave = () => Response.json(fund());
    fireEvent.blur(field('Monthly contribution'));
    await waitFor(() => expect(puts()).toHaveLength(2));
    await waitFor(() => expect(screen.queryByText('Not saved')).not.toBeInTheDocument());
  });

  it('fills in the average spent on essentials, and saves it', async () => {
    renderCard();
    await userEvent.click(screen.getByRole('button', { name: 'Use my average' }));
    await waitFor(() => expect(field('Monthly essentials')).toHaveValue('21500'));
    await waitFor(() => expect(puts().at(-1)).toMatchObject({ essentials: '21500' }), settled);
  });

  it('leaves essentials alone when there is no average yet', async () => {
    suggestion = () =>
      Response.json({ essentials_paise: 0, date_from: '2026-09-01', date_to: '2026-11-30' });
    renderCard();
    await userEvent.click(screen.getByRole('button', { name: 'Use my average' }));
    expect(
      await screen.findByText('No spending on essentials from 01 Sep – 30 Nov 2026'),
    ).toBeVisible();
    expect(field('Monthly essentials')).toHaveValue('25000');
  });

  it('takes a change saved elsewhere, unless something typed here is waiting', async () => {
    const { rerender } = renderCard();
    const elsewhere = fund({
      current_savings_paise: 9_000_000,
      result: result({ coverage_tenths: 36 }),
    });
    rerender(
      <Providers>
        <EmergencyFundCard fund={elsewhere} />
      </Providers>,
    );
    await waitFor(() => expect(field('Current savings')).toHaveValue('90000'));
    expect(screen.getByRole('img', { name: '3.6 of 6 months covered' })).toBeInTheDocument();

    // Typing that has not been saved yet stays.
    await userEvent.type(field('Monthly contribution'), '1');
    rerender(
      <Providers>
        <EmergencyFundCard fund={fund({ current_savings_paise: 1_000_000 })} />
      </Providers>,
    );
    expect(field('Monthly contribution')).toHaveValue('50001');
    expect(field('Current savings')).toHaveValue('90000');
  });
});
