import { formatOneDecimal } from '@/lib/format';

const TENTHS_PER_MONTH = 10;

interface MonthsMeterProps {
  months: number;
  /** From the API, rounded down: 25 is 2.5 months. */
  coverageTenths: number;
}

/**
 * One segment per target month, filled as far as the savings cover. Each segment is ten tenths
 * wide, so filling it needs no division.
 */
export function MonthsMeter({ months, coverageTenths }: MonthsMeterProps) {
  return (
    <div
      role="img"
      aria-label={`${formatOneDecimal(coverageTenths)} of ${months} months covered`}
      className="flex gap-1"
    >
      {Array.from({ length: months }, (_, index) => {
        const filled = Math.min(
          TENTHS_PER_MONTH,
          Math.max(0, coverageTenths - index * TENTHS_PER_MONTH),
        );
        return (
          <svg
            key={index}
            aria-hidden
            viewBox={`0 0 ${TENTHS_PER_MONTH} 1`}
            preserveAspectRatio="none"
            className="h-3 min-w-0 flex-1 overflow-hidden rounded-pill bg-hover"
          >
            {filled > 0 && <rect width={filled} height={1} className="fill-income" />}
          </svg>
        );
      })}
    </div>
  );
}
