import type { CategoryDetails } from '@/api';

import { CategoryIcon } from './CategoryIcon';

interface CategoryTagProps {
  category: CategoryDetails | undefined;
  /** A name the person typed for an Others transaction, shown in place of the category's. */
  name?: string | null;
}

/** A category's icon and name, as in a list of transactions. */
export function CategoryTag({ category, name }: CategoryTagProps) {
  if (!category) return <span className="text-ink-3">Uncategorised</span>;
  return (
    <span className="inline-flex items-center gap-2">
      <CategoryIcon category={category} size="sm" />
      <span>{name ?? category.name}</span>
    </span>
  );
}
