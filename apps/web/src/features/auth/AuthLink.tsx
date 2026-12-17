import Link from 'next/link';
import type { ComponentProps } from 'react';

/** A text link with a finger-sized target that does not push its line apart. */
export function AuthLink(props: ComponentProps<typeof Link>) {
  return (
    <Link
      className="-my-3 inline-block py-3 font-semibold text-brand underline underline-offset-4"
      {...props}
    />
  );
}
