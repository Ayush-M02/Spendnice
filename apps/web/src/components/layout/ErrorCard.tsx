'use client';

import { RotateCcw } from 'lucide-react';

import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';

interface ErrorCardProps {
  /** Next.js replaces server errors with this id in production; support can look it up. */
  digest: string | undefined;
  onRetry: () => void;
}

/** What every `error.tsx` shows. Pages outside the app shell wrap it in `<main>`. */
export function ErrorCard({ digest, onRetry }: ErrorCardProps) {
  return (
    <div className="mx-auto w-full max-w-xl">
      <Card title="Something went wrong">
        <p className="mb-4 text-ink-2">We couldn’t load this page. Your data is safe.</p>
        <Button icon={<RotateCcw aria-hidden className="size-4" />} onClick={onRetry}>
          Try again
        </Button>
        {digest !== undefined && (
          <p className="mt-4 text-small text-ink-3">Error reference: {digest}</p>
        )}
      </Card>
    </div>
  );
}
