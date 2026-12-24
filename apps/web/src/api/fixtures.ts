/** Responses for tests, shared by the features that show alerts and budgets. Built on the generated types. */
import type { AlertDetails, AlertsOverview, BudgetVsActual } from '.';

export const alert = (overrides: Partial<AlertDetails> = {}): AlertDetails => ({
  category_id: null,
  state: 'ok',
  closed_near_miss: false,
  humorous: 'Cruising along nicely.',
  serious: 'Your overall budget is on track.',
  budget_paise: 4_000_000,
  spent_paise: 2_500_000,
  left_paise: 1_500_000,
  used_percent: 63,
  is_over: false,
  months_over: 0,
  months_compared: 0,
  projected_cross: null,
  ...overrides,
});

export const alertsOverview = (overrides: Partial<AlertsOverview> = {}): AlertsOverview => ({
  month: '2026-12-01',
  alerts_enabled: true,
  humour_enabled: true,
  attention_count: 0,
  alerts: [],
  ...overrides,
});

export const vsActual = (overrides: Partial<BudgetVsActual> = {}): BudgetVsActual => ({
  months: [],
  categories: [],
  ...overrides,
});
