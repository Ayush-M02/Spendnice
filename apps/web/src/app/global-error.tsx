'use client';

import '@/styles/globals.css';

import { ErrorCard } from '@/components/layout/ErrorCard';

interface GlobalErrorProps {
  error: Error & { digest?: string };
  retry: () => void;
}

/** Replaces the root layout when that itself fails, so it brings its own <html>. */
export default function GlobalError({ error, retry }: GlobalErrorProps) {
  return (
    <html lang="en-IN">
      <body>
        <title>Something went wrong · Spendnice</title>
        <ErrorCard digest={error.digest} onRetry={retry} />
      </body>
    </html>
  );
}
