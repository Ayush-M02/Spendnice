const KEYS = [
  { label: 'Planned budget', className: 'border border-line-2 bg-plan' },
  { label: 'Actual spend', className: 'bg-brand' },
  { label: 'Over budget', className: 'bg-expense' },
] as const;

/** What the comparison's colours mean. Every figure is also in words. */
export function Legend() {
  return (
    <ul className="flex flex-wrap gap-x-4 gap-y-1 text-small text-ink-2">
      {KEYS.map(({ label, className }) => (
        <li key={label} className="flex items-center gap-1.5">
          <span aria-hidden className={`rounded-xs size-3 ${className}`} />
          {label}
        </li>
      ))}
    </ul>
  );
}
