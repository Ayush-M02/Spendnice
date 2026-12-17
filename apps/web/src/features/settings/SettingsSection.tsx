import type { ReactNode } from 'react';
import { useId } from 'react';

interface SettingsSectionProps {
  title: string;
  description: string;
  children: ReactNode;
}

export function SettingsSection({ title, description, children }: SettingsSectionProps) {
  const titleId = useId();
  return (
    <section
      aria-labelledby={titleId}
      className="grid gap-x-8 gap-y-3 border-t border-line py-6 first:border-t-0 first:pt-0 last:pb-0 lg:grid-cols-[220px_minmax(0,1fr)]"
    >
      <div>
        <h2 id={titleId} className="text-section-title">
          {title}
        </h2>
        <p className="mt-1 text-small text-ink-3">{description}</p>
      </div>
      <div className="min-w-0">{children}</div>
    </section>
  );
}
