'use client';

import { ErrorCard } from '@/components/layout/ErrorCard';

interface ErrorPageProps {
  error: Error & { digest?: string };
  retry: () => void;
}

/** For every page of the app. The shell around it stays usable. */
export default function ErrorPage({ error, retry }: ErrorPageProps) {
  return <ErrorCard digest={error.digest} onRetry={retry} />;
}
