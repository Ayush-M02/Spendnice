import { cva } from 'class-variance-authority';

import { initials } from '@/lib/format';

const avatar = cva(
  'grid shrink-0 place-items-center rounded-pill bg-brand-weak font-bold text-brand',
  { variants: { size: { sm: 'size-8 text-label', lg: 'size-24 text-page-title' } } },
);

/** The person's initials. Photos arrive with the photo upload. */
export function Avatar({ fullName, size }: { fullName: string; size: 'sm' | 'lg' }) {
  return (
    <span aria-hidden className={avatar({ size })}>
      {initials(fullName)}
    </span>
  );
}
