import type { ComponentPropsWithRef, ReactNode } from 'react';

interface IconButtonProps extends Omit<ComponentPropsWithRef<'button'>, 'children'> {
  /** What it does, for screen readers: "Edit Swiggy". */
  'aria-label': string;
  icon: ReactNode;
}

/** A round button with only an icon, such as a row's Edit and Delete. */
export function IconButton({ icon, className = '', ...props }: IconButtonProps) {
  return (
    <button
      type="button"
      className={`inline-grid size-11 place-items-center rounded-pill text-ink-2 hover:bg-hover disabled:opacity-60 ${className}`}
      {...props}
    >
      {icon}
    </button>
  );
}
