'use client';

import { cva } from 'class-variance-authority';
import { CircleCheck, Mail, TriangleAlert } from 'lucide-react';
import type { ReactNode } from 'react';
import { useEffect } from 'react';

import { AuthHeading } from './AuthHeading';

const iconTile = cva('grid size-14 place-items-center rounded-md', {
  variants: {
    kind: {
      mail: 'bg-brand-weak text-brand',
      success: 'bg-income-weak text-income',
      problem: 'bg-warning-weak text-warning',
    },
  },
});

const ICONS = { mail: Mail, success: CircleCheck, problem: TriangleAlert } as const;

interface AuthMessageProps {
  kind: keyof typeof ICONS;
  title: string;
  body: ReactNode;
  /** What to do next. */
  children: ReactNode;
}

/** A result that takes the place of a form, such as "Check your email". */
export function AuthMessage({ kind, title, body, children }: AuthMessageProps) {
  // The address stays the same, so the tab's title has to say what changed.
  useEffect(() => {
    const before = document.title;
    document.title = `${title} · Spendnice`;
    return () => {
      document.title = before;
    };
  }, [title]);
  const Icon = ICONS[kind];
  return (
    <>
      <div className={iconTile({ kind })}>
        <Icon aria-hidden className="size-7" />
      </div>
      <AuthHeading title={title} takesFocus>
        {body}
      </AuthHeading>
      <div className="flex flex-col gap-3">{children}</div>
    </>
  );
}
