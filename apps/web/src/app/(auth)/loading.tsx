import { AuthCard } from '@/features/auth';

export default function Loading() {
  return (
    <AuthCard>
      <p role="status" className="sr-only">
        Loading
      </p>
      <div className="h-9 w-48 animate-pulse rounded-sm bg-hover" />
      <div className="h-12 animate-pulse rounded-pill bg-hover" />
      <div className="h-12 animate-pulse rounded-pill bg-hover" />
    </AuthCard>
  );
}
