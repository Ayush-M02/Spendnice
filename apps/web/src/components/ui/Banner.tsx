import { cva } from 'class-variance-authority';
import { CircleAlert, Info, TriangleAlert } from 'lucide-react';
import type { ReactNode } from 'react';

const banner = cva('flex items-start gap-3 rounded-md px-4 py-3 text-ink', {
  variants: {
    variant: { info: 'bg-brand-weak', warning: 'bg-warning-weak', error: 'bg-expense-weak' },
  },
});

const ICONS = { info: Info, warning: TriangleAlert, error: CircleAlert } as const;

interface BannerProps {
  variant: keyof typeof ICONS;
  children: ReactNode;
}

/** A message inside the page. Problems are read out as soon as they appear. */
export function Banner({ variant, children }: BannerProps) {
  const Icon = ICONS[variant];
  return (
    <div role={variant === 'info' ? undefined : 'alert'} className={banner({ variant })}>
      <Icon aria-hidden className="mt-0.5 size-5 shrink-0" />
      <div>{children}</div>
    </div>
  );
}
