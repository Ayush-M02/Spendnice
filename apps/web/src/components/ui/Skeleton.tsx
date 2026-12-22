interface SkeletonProps {
  /** Size and shape, to match what it stands in for. */
  className: string;
}

/** A grey shape where content will appear. Still for people who prefer less motion. */
export function Skeleton({ className }: SkeletonProps) {
  return (
    <div
      aria-hidden
      className={`animate-pulse rounded-sm bg-hover motion-reduce:animate-none ${className}`}
    />
  );
}
