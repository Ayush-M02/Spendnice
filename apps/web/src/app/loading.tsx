export default function Loading() {
  return (
    <main aria-busy className="mx-auto flex max-w-xl flex-col gap-6 p-4 md:p-8">
      <p role="status" className="sr-only">
        Loading
      </p>
      <div className="h-9 w-40 animate-pulse rounded-sm bg-hover" />
      <div className="h-32 animate-pulse rounded-lg bg-surface" />
      <div className="h-36 animate-pulse rounded-lg bg-surface" />
    </main>
  );
}
