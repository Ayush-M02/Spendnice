import type { ReactNode } from 'react';

import { Logo } from '@/components/ui/Logo';

/** The card every auth page sits in. On narrow screens it also carries the logo. */
export function AuthCard({ children }: { children: ReactNode }) {
  return (
    <main className="flex w-full max-w-105 flex-col gap-4">
      <div className="flex flex-col gap-4 rounded-lg bg-surface px-5 py-6 shadow-card min-[900px]:p-8">
        <div className="mb-2 min-[900px]:hidden">
          <Logo />
        </div>
        {children}
      </div>
      <p className="text-center text-small text-ink-2">
        Your statements are read once, then deleted.
      </p>
    </main>
  );
}
