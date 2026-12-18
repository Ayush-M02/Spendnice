import Image from 'next/image';

/** The app icon and the smiling wordmark (docs/design/LOGO.md). */
export function Logo({ wordmarkClassName = '' }: { wordmarkClassName?: string }) {
  return (
    <span role="img" aria-label="Spendnice" className="inline-flex items-center gap-3">
      <Image src="/brand/app-icon-192.png" alt="" width={40} height={40} unoptimized priority />
      <span
        aria-hidden
        className={`text-page-title leading-none whitespace-nowrap text-ink ${wordmarkClassName}`}
      >
        Spend
        <span className="relative inline-block text-brand after:absolute after:inset-x-[12%] after:-bottom-[0.2em] after:h-[0.2em] after:rounded-[0_0_50%_50%/0_0_100%_100%] after:border-b-[0.09em] after:border-accent">
          n
          <span className="relative inline-block before:absolute before:-top-[0.02em] before:left-1/2 before:size-[0.2em] before:-translate-x-1/2 before:rounded-pill before:bg-accent">
            ı
          </span>
          ce
        </span>
      </span>
    </span>
  );
}
