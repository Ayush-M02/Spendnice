import { cva } from 'class-variance-authority';
import Image from 'next/image';

import { initials } from '@/lib/format';

const avatar = cva(
  'grid shrink-0 place-items-center overflow-hidden rounded-pill bg-brand-weak font-bold text-brand',
  { variants: { size: { sm: 'size-8 text-label', lg: 'size-24 text-page-title' } } },
);
const PIXELS = { sm: 32, lg: 96 } as const;

interface AvatarProps {
  fullName: string;
  /** From the API, which changes it whenever the photo changes. */
  photoUrl?: string | null | undefined;
  size: 'sm' | 'lg';
}

/** The person's photo, or their initials. Decoration: the name is always written nearby. */
export function Avatar({ fullName, photoUrl, size }: AvatarProps) {
  return (
    <span aria-hidden className={avatar({ size })}>
      {photoUrl ? (
        <Image
          src={photoUrl}
          alt=""
          width={PIXELS[size]}
          height={PIXELS[size]}
          // The API already sends a small square, and only to its owner.
          unoptimized
          className="size-full object-cover"
        />
      ) : (
        initials(fullName)
      )}
    </span>
  );
}
