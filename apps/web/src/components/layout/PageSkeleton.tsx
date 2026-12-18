/** What the app's pages show while they load. */
export function PageSkeleton() {
  return (
    <div aria-busy className="flex flex-col gap-6">
      <p role="status" className="sr-only">
        Loading
      </p>
      <div className="h-9 w-56 animate-pulse rounded-sm bg-hover" />
      <div className="h-80 animate-pulse rounded-lg bg-surface" />
    </div>
  );
}
