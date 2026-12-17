import type { ReactNode } from 'react';
import { useId } from 'react';

export interface FieldProps {
  label: string;
  error?: string | undefined;
  /** Help shown under the control. */
  hint?: ReactNode;
}

interface ControlProps {
  id: string;
  'aria-invalid': boolean;
  'aria-describedby': string | undefined;
}

/** How every text box and select looks. 16px text, because iPhones zoom in on anything smaller. */
export const controlClass =
  'min-h-12 w-full rounded-pill border border-line-2 bg-surface px-4 text-[1rem] text-ink aria-invalid:border-expense disabled:cursor-not-allowed disabled:opacity-60';

/** A label, its control, help and error, tied together for screen readers. */
export function Field({
  label,
  error,
  hint,
  children,
}: FieldProps & { children: (control: ControlProps) => ReactNode }) {
  const id = useId();
  const describedBy = [hint && `${id}-hint`, error && `${id}-error`].filter(Boolean).join(' ');
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="text-small font-medium text-ink-2">
        {label}
      </label>
      {children({
        id,
        'aria-invalid': error !== undefined,
        'aria-describedby': describedBy || undefined,
      })}
      {hint && <div id={`${id}-hint`}>{hint}</div>}
      {error && (
        <p id={`${id}-error`} className="text-small font-medium text-expense">
          {error}
        </p>
      )}
    </div>
  );
}
