import { cva } from 'class-variance-authority';
import type { ReactNode } from 'react';

const chip = cva(
  'inline-flex items-center gap-1 rounded-pill px-2.5 py-1 text-label whitespace-nowrap',
  {
    variants: {
      variant: {
        neutral: 'bg-hover text-ink-2',
        income: 'bg-income-weak text-income',
        warning: 'bg-warning-weak text-warning',
      },
    },
  },
);

interface ChipProps {
  variant: 'neutral' | 'income' | 'warning';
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
