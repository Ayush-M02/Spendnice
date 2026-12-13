/** Display only. Amounts arrive from the API in paise and are never calculated with here. */

const MINUS = '−';
const EN_DASH = '–';
const PAISE_PER_RUPEE = 100;
const BYTES_PER_MB = 1024 * 1024;
const MONTHS = [
  ...['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun'],
  ...['Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'],
];

const wholeNumber = new Intl.NumberFormat('en-IN', { maximumFractionDigits: 0 });
const twoDecimals = new Intl.NumberFormat('en-IN', { minimumFractionDigits: 2 });

interface FormatINROptions {
  /** `income` shows +, `expense` shows −. Without it, only negative amounts get a sign. */
  sign?: 'income' | 'expense';
}

/** `15000000` → `₹1,50,000`. Paise appear only when they are not zero. */
export function formatINR(paise: number, { sign }: FormatINROptions = {}): string {
  if (!Number.isSafeInteger(paise)) {
    throw new RangeError('Amounts must be whole paise');
  }
  const formatter = paise % PAISE_PER_RUPEE === 0 ? wholeNumber : twoDecimals;
  const amount = `₹${formatter.format(Math.abs(paise) / PAISE_PER_RUPEE)}`;
  if (sign === 'income') return `+${amount}`;
  if (sign === 'expense' || paise < 0) return `${MINUS}${amount}`;
  return amount;
}

/** `2026-12-11` → `11 Dec 2026` */
export function formatDate(isoDate: string): string {
  const { day, month, year } = parseIsoDate(isoDate);
  return `${day} ${month} ${year}`;
}

/** `2026-12-11` → `11 Dec` */
export function formatDateShort(isoDate: string): string {
  const { day, month } = parseIsoDate(isoDate);
  return `${day} ${month}`;
}

/** `01 Dec – 11 Dec 2026`, naming both years only when they differ. */
export function formatRange(fromIso: string, toIso: string): string {
  if (fromIso === toIso) return formatDate(fromIso);
  const sameYear = parseIsoDate(fromIso).year === parseIsoDate(toIso).year;
  const from = sameYear ? formatDateShort(fromIso) : formatDate(fromIso);
  return `${from} ${EN_DASH} ${formatDate(toIso)}`;
}

/** `10485760` → `10 MB` */
export function formatFileSize(bytes: number): string {
  return `${wholeNumber.format(bytes / BYTES_PER_MB)} MB`;
}

// Split by hand: `new Date('2026-12-11')` is midnight UTC, the previous day in the Americas.
function parseIsoDate(isoDate: string) {
  const [, year, monthNumber, day] = /^(\d{4})-(\d{2})-(\d{2})$/.exec(isoDate) ?? [];
  const month = MONTHS[Number(monthNumber) - 1];
  if (!year || !month || !day) {
    throw new RangeError('Expected a date such as 2026-12-11');
  }
  return { day, month, year };
}
