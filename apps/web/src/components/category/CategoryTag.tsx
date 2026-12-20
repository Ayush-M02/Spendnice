import type { CategoryDetails } from '@/api';

import { CategoryIcon } from './CategoryIcon';

/** A category's icon and name, as in a list of transactions. */
export function CategoryTag({ category }: { category: CategoryDetails | undefined }) {
  if (!category) return <span className="text-ink-3">Uncategorised</span>;
  return (
    <span className="inline-flex items-center gap-2">
      <CategoryIcon category={category} size="sm" />
      <span>{category.name}</span>
    </span>
  );
}
