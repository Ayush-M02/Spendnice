import type { ComponentProps, ReactNode } from 'react';

import type { FieldProps } from './Field';
import { controlClass, Field } from './Field';

export interface TextFieldProps extends ComponentProps<'input'>, FieldProps {
  /** Fixed text drawn inside the input, at its start, such as +91. */
  startText?: string;
  /** A button drawn inside the input, at its end. */
  endAction?: ReactNode;
}

/** A labelled input: `<TextField label="Email" error={…} {...form.register('email')} />`. */
export function TextField({ label, error, hint, startText, endAction, ...props }: TextFieldProps) {
  return (
    <Field label={label} error={error} hint={hint}>
      {(control) => (
        <div className="relative">
          {startText && (
            <span className="pointer-events-none absolute inset-y-0 left-4 flex items-center text-ink-3">
              {startText}
            </span>
          )}
          <input
            {...control}
            className={`${controlClass} ${startText ? 'pl-13' : ''} ${endAction ? 'pr-13' : ''}`}
            {...props}
          />
          {endAction && (
            <div className="absolute inset-y-0 right-1 flex items-center">{endAction}</div>
          )}
        </div>
      )}
    </Field>
  );
}
