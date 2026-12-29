'use client';

import { useRef, useState } from 'react';

import type { CategoryDetails, CategorySpendDetails, PeriodDetails } from '@/api';
import { Donut, EmptyDonut } from '@/components/charts/Donut';
import { categoryFill, categoryIcon } from '@/components/category/CategoryIcon';
import { Card } from '@/components/ui/Card';
import { formatINR, formatTenths } from '@/lib/format';

import { CategoryPanel } from './CategoryPanel';

interface SpendDonutProps {
  /** The period's spending by category, in registry order, as the API sends it. */
  spending: readonly CategorySpendDetails[];
  categories: readonly CategoryDetails[];
  totalPaise: number;
  period: PeriodDetails;
}

/**
 * Where your money went (§4.3). A category's name and amount appear in the hole only while it
 * is pointed at (or focused, or chosen); choosing it opens its detail below.
 */
export function SpendDonut({ spending, categories, totalPaise, period }: SpendDonutProps) {
  const [chosen, setChosen] = useState<string | null>(null);
  const [pointed, setPointed] = useState<string | null>(null);
  const slices = useRef(new Map<string, SVGGElement>());
  const byId = new Map(categories.map((category) => [category.id, category]));
  const named = spending.flatMap((spend) => {
    const category = byId.get(spend.category_id);
    return category ? [{ ...spend, category }] : [];
  });
  // A refresh can take the chosen category away, for example after a delete.
  const selected = named.find((row) => row.category_id === chosen) ?? null;
  const shown = named.find((row) => row.category_id === pointed) ?? selected;
  const toggle = (id: string) => setChosen((current) => (current === id ? null : id));
  const close = () => {
    if (selected) slices.current.get(selected.category_id)?.focus();
    setChosen(null);
  };

  return (
    <Card
      title="Where your money went"
      actions={
        named.length > 0 && (
          <span className="text-small text-ink-2">Point at or tap a slice for details</span>
        )
      }
    >
      {named.length === 0 ? (
        // The chart's place, greyed, so the page keeps its shape until there is spending.
        <div className="flex flex-col items-center gap-3">
          <EmptyDonut
            label="No spending in this period"
            centre={{ value: formatINR(0), caption: 'No spending yet' }}
          />
          <p className="text-small text-ink-2">Expenses you add show here by category.</p>
        </div>
      ) : (
        <div className="flex flex-col gap-5">
          <div className="flex justify-center">
            <Donut
              label={`Spending by category, ${formatINR(totalPaise)} in all`}
              slices={named.map((row) => ({
                id: row.category_id,
                value: row.amount_paise,
                fill: categoryFill(row.category.color_token),
                icon: categoryIcon(row.category.icon),
                label: `${row.category.name}, ${formatINR(row.amount_paise)}, ${formatTenths(row.share_tenths)} of spending`,
              }))}
              selectedId={selected?.category_id ?? null}
              onSelect={toggle}
              onPoint={setPointed}
              sliceRef={(id, element) => {
                if (element) slices.current.set(id, element);
                else slices.current.delete(id);
              }}
              centre={
                shown
                  ? { value: formatINR(shown.amount_paise), caption: shown.category.name }
                  : { value: formatINR(totalPaise), caption: 'All spending' }
              }
            />
          </div>
          <div>
            {selected && (
              <CategoryPanel
                key={selected.category_id}
                category={selected.category}
                period={period}
                onClose={close}
              />
            )}
          </div>
        </div>
      )}
    </Card>
  );
}
