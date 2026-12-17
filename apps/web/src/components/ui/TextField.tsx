import type { ComponentProps, ReactNode } from 'react';
import { useId } from 'react';

export interface TextFieldProps extends ComponentProps<'input'> {
  label: string;
  error?: string | undefined;
  /** Help shown under the input. */
  hint?: ReactNode;
  /** A button drawn inside the input, at its end. */
  endAction?: ReactNode;
}

/** A labelled input: `<TextField label="Email" error={…} {...form.register('email')} />`. */
export function TextField({ label, error, hint, endAction, className, ...props }: TextFieldProps) {
  const id = useId();
  const describedBy = [hint && `${id}-hint`, error && `${id}-error`].filter(Boolean).join(' ');
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="text-small font-medium text-ink-2">
        {label}
      </label>
      <div className="relative">
        {/* 16px text, because iPhones zoom in on anything smaller. */}
        <input
          id={id}
          aria-invalid={error !== undefined}
          aria-describedby={describedBy || undefined}
          className={`min-h-12 w-full rounded-pill border border-line-2 bg-surface px-4 text-[1rem] text-ink aria-invalid:border-expense ${endAction ? 'pr-13' : ''} ${className ?? ''}`}
          {...props}
        />
        {endAction && (
          <div className="absolute inset-y-0 right-1 flex items-center">{endAction}</div>
        )}
      </div>
      {hint && <div id={`${id}-hint`}>{hint}</div>}
      {error && (
        <p id={`${id}-error`} className="text-small font-medium text-expense">
          {error}
        </p>
      )}
    </div>
  );
}
