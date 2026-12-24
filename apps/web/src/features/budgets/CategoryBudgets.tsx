'use client';

import { Pencil, PiggyBank, Plus, Trash2, TriangleAlert } from 'lucide-react';
import { useRef, useState } from 'react';

import type { BudgetOverview, BudgetPeriod, CategoryBudgetDetails, CategoryDetails } from '@/api';
import {
  BudgetPeriod as BudgetPeriods,
  useBudgetsDeleteCategory,
  useBudgetsSaveCategoryPeriod,
} from '@/api';
import { CategoryTag } from '@/components/category/CategoryTag';
import { Button } from '@/components/ui/Button';
import { ConfirmDialog } from '@/components/ui/Dialog';
import { EmptyState } from '@/components/ui/EmptyState';
import { IconButton } from '@/components/ui/IconButton';
import { SelectField } from '@/components/ui/Select';
import { narrowStacked } from '@/components/ui/table';
import { useApiMutation } from '@/lib/api/mutation';
import { formatINR, formatMonth } from '@/lib/format';
import { showToast } from '@/lib/toast';
import { useRefreshAll } from '@/lib/useRefreshAll';
import { useSavedValue } from '@/lib/useSavedValue';

import type { CategoryBudgetEdit } from './CategoryBudgetDialog';
import { CategoryBudgetDialog } from './CategoryBudgetDialog';
import { PERIOD_LABELS } from './labels';

interface CategoryBudgetsProps {
  overview: BudgetOverview;
  /** The registry, for names, icons and colours. */
  categories: readonly CategoryDetails[];
  /** Only the current month's budgets can be changed. */
  isCurrent: boolean;
  /** Categories whose alert warns that they are close to the limit: their bar turns amber. */
  nearIds?: ReadonlySet<string>;
}

/** The Category-wise tab: one row per category budget, and what they add up to (§6.2). */
export function CategoryBudgets({
  overview,
  categories,
  isCurrent,
  nearIds,
}: CategoryBudgetsProps) {
  const { settings, category_period: period, averages } = overview;
  const byId = new Map(categories.map((category) => [category.id, category]));
  const budgeted = new Set(settings.category_budgets.map(({ category_id }) => category_id));
  const choices = categories.filter(({ type, id }) => type === 'expense' && !budgeted.has(id));

  const addButton = useRef<HTMLButtonElement>(null);
  const table = useRef<HTMLTableElement>(null);
  const [editing, setEditing] = useState<CategoryBudgetEdit | null>(null);
  const [removing, setRemoving] = useState<CategoryDetails | null>(null);
  const lastEdited = useRef<string | null>(null);

  const refreshAll = useRefreshAll();
  const remove = useApiMutation(useBudgetsDeleteCategory, {
    successMessage: 'Category budget removed',
    onSuccess: () => setRemoving(null),
    onError: (error) => {
      if (error.code !== 'NOT_FOUND') return false;
      // Removed already, such as on another device.
      setRemoving(null);
      showToast({ variant: 'info', title: 'That budget was already removed' });
      void refreshAll();
      return true;
    },
  });

  const add = () => {
    lastEdited.current = null;
    setEditing({ mode: 'add', choices });
  };
  const addLabel = (
    <>
      <Plus aria-hidden className="size-4" />
      Add category budget
    </>
  );

  return (
    // The table turns into cards when this box is narrow, whatever the window's width.
    <div className="@container flex flex-col gap-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <h2 className="text-section-title">Category budgets</h2>
        {isCurrent && (
          <div className="flex flex-wrap items-end gap-3">
            <PeriodChoice saved={period} />
            <Button ref={addButton} size="sm" disabled={choices.length === 0} onClick={add}>
              {addLabel}
            </Button>
          </div>
        )}
      </div>
      {overview.categories.length === 0 ? (
        <EmptyState
          icon={<PiggyBank aria-hidden className="size-7" />}
          title="No category budgets yet"
          actions={
            isCurrent && (
              <Button size="sm" onClick={add}>
                {addLabel}
              </Button>
            )
          }
        >
          {isCurrent
            ? 'Give your biggest spending categories a limit, like ₹5,000 for Food & Dining.'
            : `${formatMonth(overview.month.month)} had no category budgets.`}
        </EmptyState>
      ) : (
        <>
          <table ref={table} className={narrowStacked.table}>
            <thead className={narrowStacked.head}>
              <tr className="border-b border-line">
                <th scope="col" className="py-2 pr-3 font-medium">
                  Category
                </th>
                <th scope="col" className="py-2 pr-3 text-right font-medium">
                  {period === 'weekly' ? 'Budget / week' : 'Budget'}
                </th>
                <th scope="col" className="py-2 pr-3 text-right font-medium">
                  Spent
                </th>
                <th scope="col" className="py-2 pr-3 text-right font-medium">
                  Left / over
                </th>
                <th scope="col" className="w-1/4 py-2 pr-3 font-medium">
                  Used
                </th>
                {isCurrent && (
                  <th scope="col" className="py-2 text-right font-medium">
                    <span className="sr-only">Actions</span>
                  </th>
                )}
              </tr>
            </thead>
            <tbody className={narrowStacked.body}>
              {overview.categories.map((row) => {
                const category = byId.get(row.category_id);
                const name = category?.name ?? row.category_id;
                return (
                  <BudgetRow
                    key={row.category_id}
                    row={row}
                    category={category}
                    period={period}
                    isNear={nearIds?.has(row.category_id) ?? false}
                    actions={
                      isCurrent &&
                      category && (
                        <>
                          <IconButton
                            data-edit={row.category_id}
                            aria-label={`Edit ${name} budget`}
                            icon={<Pencil aria-hidden className="size-4" />}
                            onClick={() => {
                              lastEdited.current = row.category_id;
                              setEditing({ mode: 'edit', category, amountPaise: row.amount_paise });
                            }}
                          />
                          <IconButton
                            aria-label={`Remove ${name} budget`}
                            icon={<Trash2 aria-hidden className="size-4" />}
                            onClick={() => setRemoving(category)}
                          />
                        </>
                      )
                    }
                  />
                );
              })}
            </tbody>
          </table>
          <Footnote overview={overview} />
        </>
      )}
      <CategoryBudgetDialog
        editing={editing}
        onClose={() => setEditing(null)}
        period={period}
        averages={averages}
        // The row's Edit after an edit; Add after adding, or if that row has gone.
        returnFocusTo={() =>
          (lastEdited.current &&
            table.current?.querySelector<HTMLElement>(`[data-edit="${lastEdited.current}"]`)) ||
          addButton.current
        }
      />
      <ConfirmDialog
        title={removing ? `Remove the ${removing.name} budget?` : 'Remove this budget?'}
        open={removing !== null}
        onOpenChange={(open) => {
          if (!open) setRemoving(null);
        }}
        // Its row goes, so the focus goes to Add.
        returnFocusTo={addButton}
        confirmLabel="Remove"
        isPending={remove.isPending}
        onConfirm={() => {
          if (removing) remove.mutate({ categoryId: removing.id });
        }}
      >
        {removing &&
          `From this month, ${removing.name} has no budget of its own. Earlier months keep theirs.`}
      </ConfirmDialog>
    </div>
  );
}

interface BudgetRowProps {
  row: CategoryBudgetDetails;
  category: CategoryDetails | undefined;
  period: BudgetPeriod;
  isNear: boolean;
  actions: React.ReactNode;
}

function BudgetRow({ row, category, period, isNear, actions }: BudgetRowProps) {
  const { usage } = row;
  const tone = usage.is_over ? 'over' : isNear ? 'near' : 'ok';
  return (
    <tr className={narrowStacked.row}>
      <td data-label="Category" className={narrowStacked.cell}>
        <CategoryTag category={category} />
      </td>
      <td
        data-label={period === 'weekly' ? 'Budget / week' : 'Budget'}
        className={`${narrowStacked.cell} text-right whitespace-nowrap tabular-nums`}
      >
        <span className="flex flex-col items-end">
          <span className="font-semibold">{formatINR(row.amount_paise)}</span>
          {period === 'weekly' && (
            <span className="text-small text-ink-2">
              {formatINR(usage.budget_paise)} this month
            </span>
          )}
        </span>
      </td>
      <td
        data-label="Spent"
        className={`${narrowStacked.cell} text-right whitespace-nowrap tabular-nums`}
      >
        {formatINR(usage.spent_paise)}
      </td>
      <td
        data-label="Left / over"
        className={`${narrowStacked.cell} text-right whitespace-nowrap tabular-nums ${usage.is_over ? 'text-expense' : ''}`}
      >
        {usage.is_over
          ? `${formatINR(-usage.left_paise)} over`
          : `${formatINR(usage.left_paise)} left`}
      </td>
      <td data-label="Used" className={narrowStacked.cell}>
        <span className="flex min-w-32 flex-1 items-center gap-2">
          <UsedBar percent={usage.used_percent} tone={tone} />
          <span
            className={`flex w-14 items-center justify-end gap-1 text-small tabular-nums ${TEXT_TONES[tone]}`}
          >
            {tone === 'near' && (
              <TriangleAlert role="img" aria-label="Close to the limit" className="size-3.5" />
            )}
            {usage.used_percent}%
          </span>
        </span>
      </td>
      {actions && <td className={narrowStacked.actions}>{actions}</td>}
    </tr>
  );
}

/** How much of the budget is used, filled to 100% at most. A percent is a width out of 100. */
type UsedTone = 'ok' | 'near' | 'over';
const FILL_TONES: Record<UsedTone, string> = {
  ok: 'fill-brand',
  near: 'fill-warning',
  over: 'fill-expense',
};
const TEXT_TONES: Record<UsedTone, string> = {
  ok: 'text-ink-2',
  near: 'text-warning',
  over: 'text-expense',
};

function UsedBar({ percent, tone }: { percent: number; tone: UsedTone }) {
  const filled = Math.min(100, Math.max(0, percent));
  // The track sets the size; the drawing fills it without widening the table.
  return (
    <span className="relative h-2 min-w-16 flex-1 overflow-hidden rounded-pill bg-hover">
      <svg
        aria-hidden
        viewBox="0 0 100 1"
        preserveAspectRatio="none"
        className="absolute inset-0 size-full"
      >
        {filled > 0 && <rect width={filled} height={1} className={FILL_TONES[tone]} />}
      </svg>
    </span>
  );
}

/** The period every category amount is for. It saves as soon as it changes. */
function PeriodChoice({ saved }: { saved: BudgetPeriod }) {
  const [shown, show] = useSavedValue(saved);
  // Not disabled while saving, which would drop the keyboard's focus; changes go in order.
  const save = useApiMutation(useBudgetsSaveCategoryPeriod, {
    inOrder: 'category-period',
    successMessage: (settings) =>
      `Category budgets are now ${settings.category_period}. Each amount stays the same.`,
    onError: () => {
      show(saved);
      return false;
    },
  });
  return (
    <SelectField
      label="Budget period"
      value={shown}
      onChange={(event) => {
        const period = event.target.value as BudgetPeriod;
        show(period);
        save.mutate({ data: { period } });
      }}
    >
      {Object.values(BudgetPeriods).map((period) => (
        <option key={period} value={period}>
          {PERIOD_LABELS[period]}
        </option>
      ))}
    </SelectField>
  );
}

/** What the category budgets add up to, against the overall budget. */
function Footnote({ overview }: { overview: BudgetOverview }) {
  const { allocation, overall } = overview;
  const month = formatMonth(overview.month.month);
  const allocated = formatINR(allocation.allocated_paise);
  if (allocation.remaining_paise === null || !overall) {
    return (
      <p className="text-small text-ink-2">
        {allocated} allocated to categories for {month}, which has no overall budget.
      </p>
    );
  }
  const intro = `${allocated} allocated to categories out of your ${formatINR(overall.budget_paise)} overall budget for ${month}.`;
  if (allocation.is_over_allocated) {
    return (
      <p className="flex items-start gap-2 text-small text-ink-2">
        <TriangleAlert aria-hidden className="mt-0.5 size-4 shrink-0 text-warning" />
        <span>
          {intro}{' '}
          <span className="font-semibold text-ink">
            Category budgets add up to more than your overall budget.
          </span>
        </span>
      </p>
    );
  }
  return (
    <p className="text-small text-ink-2">
      {intro}{' '}
      {allocation.remaining_paise === 0
        ? 'Nothing is left for rent and categories without their own budget.'
        : `The remaining ${formatINR(allocation.remaining_paise)} covers rent and categories without their own budget.`}
    </p>
  );
}
