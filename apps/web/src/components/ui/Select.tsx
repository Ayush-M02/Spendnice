import { ChevronDown } from 'lucide-react';
import type { ComponentProps } from 'react';

import type { FieldProps } from './Field';
import { controlClass, Field } from './Field';

/** The browser's own select, which phones show as a full-size picker. Needs a label. */
export function Select({ className = '', ...props }: ComponentProps<'select'>) {
  return (
    <div className={`relative ${className}`}>
      <select className={`${controlClass} cursor-pointer appearance-none pr-11`} {...props} />
      <ChevronDown
        aria-hidden
        className="pointer-events-none absolute inset-y-0 right-4 my-auto size-4 text-ink-2"
      />
    </div>
  );
}

export function SelectField({
  label,
  error,
  hint,
  ...props
}: ComponentProps<'select'> & FieldProps) {
  return (
    <Field label={label} error={error} hint={hint}>
      {(control) => <Select {...control} {...props} />}
    </Field>
  );
}
