import type { ReactNode } from 'react';

interface PageHeaderProps {
  title: string;
  children?: ReactNode;
  /** The page's main button. */
  action?: ReactNode;
}

export function PageHeader({ title, children, action }: PageHeaderProps) {
  return (
    <header className="flex flex-wrap items-end justify-between gap-4">
      <div className="flex min-w-0 flex-col gap-1">
        <h1 className="text-page-title break-words">{title}</h1>
        {children && <p className="text-ink-2">{children}</p>}
      </div>
      {action}
    </header>
  );
}
