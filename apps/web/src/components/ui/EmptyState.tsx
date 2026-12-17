import type { ReactNode } from 'react';

interface EmptyStateProps {
  icon: ReactNode;
  title: string;
  children: ReactNode;
}

export function EmptyState({ icon, title, children }: EmptyStateProps) {
  return (
    <section className="flex flex-col items-center gap-3 rounded-lg bg-surface px-5 py-14 text-center shadow-card">
      <div className="grid size-14 place-items-center rounded-md bg-brand-weak text-brand">
        {icon}
      </div>
      <h2 className="text-section-title">{title}</h2>
      <p className="max-w-[46ch] text-ink-2">{children}</p>
    </section>
  );
}
