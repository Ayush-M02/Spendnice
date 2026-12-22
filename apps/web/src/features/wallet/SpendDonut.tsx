'use client';

import { PieChart } from 'lucide-react';
import { useId, useRef, useState } from 'react';

import type { CategoryDetails, CategorySpendDetails, PeriodDetails } from '@/api';
import { Donut } from '@/components/charts/Donut';
import { CategoryIcon, categoryFill, categoryIcon } from '@/components/category/CategoryIcon';
import { Card } from '@/components/ui/Card';
import { EmptyState } from '@/components/ui/EmptyState';
import { formatINR, formatTenths } from '@/lib/format';

import { CategoryPanel } from './CategoryPanel';

interface SpendDonutProps {
  /** The period's spending by category, in registry order, as the API sends it. */
  spending: readonly CategorySpendDetails[];
  categories: readonly CategoryDetails[];
  totalPaise: number;
  period: PeriodDetails;
}

/** Where your money went (§4.3): the donut, the same figures as a list, and one category's detail. */
export function SpendDonut({ spending, categories, totalPaise, period }: SpendDonutProps) {
  const [chosen, setChosen] = useState<string | null>(null);
  const rows = useRef(new Map<string, HTMLButtonElement>());
  const panelId = useId();
  const byId = new Map(categories.map((category) => [category.id, category]));
  const named = spending.flatMap((spend) => {
    const category = byId.get(spend.category_id);
    return category ? [{ ...spend, category }] : [];
  });
  // A refresh can take the chosen category away, for example after a delete.
  const selected = named.find((row) => row.category_id === chosen) ?? null;
  const toggle = (id: string) => setChosen((current) => (current === id ? null : id));
  const close = () => {
    if (selected) rows.current.get(selected.category_id)?.focus();
    setChosen(null);
  };

  return (
    <Card
      title="Where your money went"
      actions={
        named.length > 0 && (
          <span className="text-small text-ink-2">Tap a slice or a category for details</span>
        )
      }
    >
      {named.length === 0 ? (
        <EmptyState
          icon={<PieChart aria-hidden className="size-7" />}
          title="No spending in this period"
        >
          <p>Pick another period or add a transaction.</p>
        </EmptyState>
      ) : (
        <div className="flex flex-col gap-5">
          <div className="grid items-center gap-5 sm:grid-cols-[minmax(10rem,15rem)_minmax(0,1fr)]">
            <div className="flex justify-center">
              <Donut
                label={`Spending by category, ${formatINR(totalPaise)} in all: ${named
                  .map((row) => `${row.category.name} ${formatINR(row.amount_paise)}`)
                  .join(', ')}`}
                slices={named.map((row) => ({
                  id: row.category_id,
                  value: row.amount_paise,
                  fill: categoryFill(row.category.color_token),
                  icon: categoryIcon(row.category.icon),
                  title: `${row.category.name}: ${formatINR(row.amount_paise)}, ${formatTenths(row.share_tenths)}`,
                }))}
                selectedId={selected?.category_id ?? null}
                onSelect={toggle}
                centre={
                  selected
                    ? { value: formatINR(selected.amount_paise), caption: selected.category.name }
                    : { value: formatINR(totalPaise), caption: 'All spending' }
                }
              />
            </div>
            <ul aria-label="Spending by category" className="flex flex-col">
              {named.map((row) => (
                <li key={row.category_id}>
                  <button
                    type="button"
                    ref={(button) => {
                      if (button) rows.current.set(row.category_id, button);
                      else rows.current.delete(row.category_id);
                    }}
                    aria-pressed={row.category_id === selected?.category_id}
                    aria-controls={panelId}
                    onClick={() => toggle(row.category_id)}
                    className="grid min-h-11 w-full grid-cols-[auto_minmax(0,1fr)_auto_3.5rem] items-center gap-3 rounded-sm px-2 text-left hover:bg-hover aria-pressed:bg-brand-weak"
                  >
                    <CategoryIcon category={row.category} size="sm" />
                    <span className="truncate">{row.category.name}</span>
                    <span className="tabular-nums">{formatINR(row.amount_paise)}</span>
                    <span className="text-right text-small text-ink-2 tabular-nums">
                      {formatTenths(row.share_tenths)}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          </div>
          <div id={panelId}>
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
