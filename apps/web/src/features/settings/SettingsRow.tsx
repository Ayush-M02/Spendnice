import type { ReactNode } from 'react';

interface SettingsRowProps {
  icon: ReactNode;
  title: string;
  description?: string;
  /** Set it when the control points here with `aria-describedby`. */
  descriptionId?: string;
  /** The control, at the end of the row. It wraps below when there is no room. */
  children: ReactNode;
}

export function SettingsRow({
  icon,
  title,
  description,
  descriptionId,
  children,
}: SettingsRowProps) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 py-2">
      <div className="flex min-w-0 flex-1 basis-40 items-center gap-3">
        <span aria-hidden className="shrink-0 text-ink-2 [&>svg]:size-5">
          {icon}
        </span>
        <div className="min-w-0">
          <p className="text-body-strong">{title}</p>
          {description && (
            <p id={descriptionId} className="text-small text-ink-3">
              {description}
            </p>
          )}
        </div>
      </div>
      <div className="ml-auto">{children}</div>
    </div>
  );
}
