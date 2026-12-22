import type { LucideIcon } from 'lucide-react';
import {
  ArrowLeftRight,
  Banknote,
  Briefcase,
  Car,
  CirclePlus,
  Clapperboard,
  CreditCard,
  GraduationCap,
  HeartPulse,
  House,
  Laptop,
  Percent,
  PiggyBank,
  Shapes,
  ShoppingBag,
  ShoppingCart,
  Tag,
  Undo2,
  Utensils,
  Zap,
} from 'lucide-react';

import type { CategoryDetails } from '@/api';

/** The API names each category's icon (DATA_MODEL.md §3); these are the matching drawings. */
const ICONS: Record<string, LucideIcon> = {
  house: House,
  utensils: Utensils,
  'shopping-cart': ShoppingCart,
  'shopping-bag': ShoppingBag,
  car: Car,
  zap: Zap,
  clapperboard: Clapperboard,
  'heart-pulse': HeartPulse,
  'graduation-cap': GraduationCap,
  shapes: Shapes,
  briefcase: Briefcase,
  laptop: Laptop,
  percent: Percent,
  'undo-2': Undo2,
  'circle-plus': CirclePlus,
  'piggy-bank': PiggyBank,
  'credit-card': CreditCard,
  banknote: Banknote,
  'arrow-left-right': ArrowLeftRight,
};

// Written out so Tailwind sees every class. Keys are the API's colour tokens: `bg` for an
// icon's circle, `fill` for a chart's slice.
const COLOURS: Record<string, { bg: string; fill: string }> = {
  'cat-rent': { bg: 'bg-cat-rent', fill: 'fill-cat-rent' },
  'cat-food': { bg: 'bg-cat-food', fill: 'fill-cat-food' },
  'cat-groc': { bg: 'bg-cat-groc', fill: 'fill-cat-groc' },
  'cat-shop': { bg: 'bg-cat-shop', fill: 'fill-cat-shop' },
  'cat-trans': { bg: 'bg-cat-trans', fill: 'fill-cat-trans' },
  'cat-util': { bg: 'bg-cat-util', fill: 'fill-cat-util' },
  'cat-ent': { bg: 'bg-cat-ent', fill: 'fill-cat-ent' },
  'cat-health': { bg: 'bg-cat-health', fill: 'fill-cat-health' },
  'cat-edu': { bg: 'bg-cat-edu', fill: 'fill-cat-edu' },
  'cat-oth': { bg: 'bg-cat-oth', fill: 'fill-cat-oth' },
};

/** The drawing for a category's icon name. */
export function categoryIcon(name: string): LucideIcon {
  return ICONS[name] ?? Tag;
}

/** The SVG fill class for a category's colour token, as charts draw it. */
export function categoryFill(token: string | null): string {
  return (token && COLOURS[token]?.fill) || 'fill-cat-oth';
}

const BY_TYPE = {
  expense: 'bg-surface-2 text-ink-2',
  income: 'bg-income-weak text-income',
  transfer: 'bg-transfer-weak text-transfer',
} as const;

interface CategoryIconProps {
  category: Pick<CategoryDetails, 'icon' | 'color_token' | 'type'>;
  size?: 'sm' | 'md';
}

/** A category's icon in its colour: expenses in their own fill, income and transfers by type. */
export function CategoryIcon({ category, size = 'md' }: CategoryIconProps) {
  const Icon = ICONS[category.icon] ?? Tag;
  const fill = category.color_token ? COLOURS[category.color_token]?.bg : undefined;
  const colours = fill ? `${fill} text-surface` : BY_TYPE[category.type];
  const box = size === 'sm' ? 'size-7' : 'size-9';
  return (
    <span aria-hidden className={`grid shrink-0 place-items-center rounded-pill ${box} ${colours}`}>
      <Icon className={size === 'sm' ? 'size-3.5' : 'size-4.5'} />
    </span>
  );
}
