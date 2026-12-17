'use client';

import type { ReactNode } from 'react';
import { useEffect, useRef } from 'react';

interface AuthHeadingProps {
  title: string;
  children: ReactNode;
  /** Set when this replaces another view, so keyboard and screen reader users follow along. */
  takesFocus?: boolean;
}

export function AuthHeading({ title, children, takesFocus = false }: AuthHeadingProps) {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    if (takesFocus) heading.current?.focus();
  }, [takesFocus]);
  return (
    <div className="flex flex-col gap-2">
      <h1 ref={heading} tabIndex={-1} className="text-page-title outline-none">
        {title}
      </h1>
      <p className="wrap-anywhere text-ink-2">{children}</p>
    </div>
  );
}
