import Link from 'next/link';
import type { ReactNode } from 'react';

import { Banner } from '@/components/ui/Banner';
import { Logo } from '@/components/ui/Logo';

export default function LegalLayout({ children }: { children: ReactNode }) {
  return (
    <main className="mx-auto flex max-w-3xl flex-col gap-6 p-4 md:p-8">
      <Link href="/sign-in" className="self-start py-2">
        <Logo />
      </Link>
      <article className="flex flex-col gap-4 rounded-lg bg-surface p-5 shadow-card md:p-8 [&_h2]:mt-4 [&_h2]:text-section-title [&_li]:mt-1 [&_ul]:list-disc [&_ul]:pl-5">
        {/* Remove once a lawyer has approved both pages. */}
        <Banner variant="info">
          This is a draft. It needs a legal review before Spendnice opens to the public.
        </Banner>
        {children}
      </article>
    </main>
  );
}
