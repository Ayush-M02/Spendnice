'use client';

import { ErrorCard } from '@/components/layout/ErrorCard';

interface ErrorPageProps {
  error: Error & { digest?: string };
  retry: () => void;
}

export default function ErrorPage({ error, retry }: ErrorPageProps) {
  return (
    <main className="w-full p-4 md:p-8">
      <ErrorCard digest={error.digest} onRetry={retry} />
    </main>
  );
}
