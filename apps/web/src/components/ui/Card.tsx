import type { ReactNode } from 'react';
import { useId } from 'react';

interface CardProps {
  title: string;
  /** Buttons or links beside the title. */
  actions?: ReactNode;
  children: ReactNode;
}

export function Card({ title, actions, children }: CardProps) {
  const titleId = useId();
  return (
    <section aria-labelledby={titleId} className="rounded-lg bg-surface p-5 shadow-card">
      <header className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <h2 id={titleId} className="text-section-title">
          {title}
        </h2>
        {actions}
      </header>
      {children}
    </section>
  );
}
