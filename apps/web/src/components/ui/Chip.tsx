import { cva } from 'class-variance-authority';
import type { ReactNode } from 'react';

const chip = cva(
  'inline-flex items-center gap-1 rounded-pill px-2.5 py-1 text-label whitespace-nowrap',
  {
    variants: {
      variant: {
        neutral: 'bg-hover text-ink-2',
        brand: 'bg-brand-weak text-ink',
        income: 'bg-income-weak text-income',
        expense: 'bg-expense-weak text-expense',
        transfer: 'bg-transfer-weak text-transfer',
        warning: 'bg-warning-weak text-warning',
      },
    },
  },
);

interface ChipProps {
  variant: 'neutral' | 'brand' | 'income' | 'expense' | 'transfer' | 'warning';
  icon?: ReactNode;
  children: ReactNode;
}

export function Chip({ variant, icon, children }: ChipProps) {
  return (
    <span className={chip({ variant })}>
      {icon}
      {children}
    </span>
  );
}
