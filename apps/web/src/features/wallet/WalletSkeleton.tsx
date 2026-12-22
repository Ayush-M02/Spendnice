import { Skeleton } from '@/components/ui/Skeleton';

interface WalletSkeletonProps {
  /** The greeting, when it is known. */
  title?: string;
}

/** The Wallet View's shape while its figures load. */
export function WalletSkeleton({ title }: WalletSkeletonProps) {
  return (
    <div aria-busy className="flex flex-col gap-6">
      <p role="status" className="sr-only">
        Loading
      </p>
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div className="flex flex-col gap-2">
          {title ? <h1 className="text-page-title">{title}</h1> : <Skeleton className="h-9 w-64" />}
          <Skeleton className="h-5 w-72" />
        </div>
        <Skeleton className="h-12 w-80 rounded-pill" />
      </div>
      <div className="grid gap-px overflow-hidden rounded-lg bg-surface shadow-card lg:grid-cols-[1.4fr_1fr_1fr]">
        {['w-48', 'w-32', 'w-32'].map((width, index) => (
          <div key={index} className="flex flex-col gap-3 p-5">
            <Skeleton className="h-4 w-28" />
            <Skeleton className={`h-10 ${width}`} />
            <Skeleton className="h-4 w-40" />
          </div>
        ))}
      </div>
      <Skeleton className="h-20 rounded-lg" />
    </div>
  );
}
