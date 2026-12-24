import type { CategoryBudgetDetails, CategoryDetails } from '@/api';
import { CategoryTag } from '@/components/category/CategoryTag';
import { formatINR } from '@/lib/format';

interface CategoryComparisonProps {
  /** Most used first, as the API sends them. */
  rows: readonly CategoryBudgetDetails[];
  categories: readonly CategoryDetails[];
}

/** Each category budget above what was spent in it, on one scale (§6.3). */
export function CategoryComparison({ rows, categories }: CategoryComparisonProps) {
  if (rows.length === 0) {
    return <p className="text-ink-2">Add category budgets to compare them with your spending.</p>;
  }
  const top = Math.max(
    1,
    ...rows.map(({ usage }) => Math.max(usage.budget_paise, usage.spent_paise)),
  );
  return (
    <ul className="flex flex-col gap-4">
      {rows.map(({ category_id: id, usage }) => {
        const shared = Math.min(usage.spent_paise, usage.budget_paise);
        return (
          <li
            key={id}
            className="grid items-center gap-x-4 gap-y-1 sm:grid-cols-[10rem_minmax(0,1fr)_auto]"
          >
            <span className="min-w-0">
              <CategoryTag category={categories.find((category) => category.id === id)} />
            </span>
            <span className="relative h-7 min-w-0">
              <svg
                aria-hidden
                viewBox={`0 0 ${top} 2`}
                preserveAspectRatio="none"
                className="absolute inset-0 size-full"
              >
                <rect
                  width={usage.budget_paise}
                  height={0.85}
                  vectorEffect="non-scaling-stroke"
                  className="fill-plan stroke-line-2"
                />
                {shared > 0 && (
                  <rect y={1.15} width={shared} height={0.85} className="fill-brand" />
                )}
                {usage.is_over && (
                  <rect
                    x={usage.budget_paise}
                    y={1.15}
                    width={usage.spent_paise - usage.budget_paise}
                    height={0.85}
                    className="fill-expense"
                  />
                )}
              </svg>
            </span>
            <span className="flex flex-col text-small tabular-nums sm:items-end">
              <span className="text-ink-2">Plan {formatINR(usage.budget_paise)}</span>
              <span className={usage.is_over ? 'text-expense' : ''}>
                {formatINR(usage.spent_paise)} · {usage.used_percent}%
                {usage.is_over && ` · ${formatINR(-usage.left_paise)} over`}
              </span>
            </span>
          </li>
        );
      })}
    </ul>
  );
}
