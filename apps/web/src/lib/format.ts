/** Display only. Amounts arrive from the API in paise and are never calculated with here. */

const MINUS = '−';
const EN_DASH = '–';
const PAISE_PER_RUPEE = 100;
const BYTES_PER_MB = 1024 * 1024;
const MONTH_NAMES = [
  ...['January', 'February', 'March', 'April', 'May', 'June'],
  ...['July', 'August', 'September', 'October', 'November', 'December'],
];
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

/**
 * `45050` → `450.50`, `45000` → `450`: an amount as someone would type it, to fill in a form.
 * Built from the digits, so no division can round it.
 */
export function formatAmountInput(paise: number): string {
  if (!Number.isSafeInteger(paise) || paise < 0) {
    throw new RangeError('Amounts must be whole, positive paise');
  }
  const digits = String(paise).padStart(3, '0');
  const rupees = digits.slice(0, -2);
  const rest = digits.slice(-2);
  return rest === '00' ? rupees : `${rupees}.${rest}`;
}

/** `125000` → `1,25,000` */
export function formatCount(count: number): string {
  return wholeNumber.format(count);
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

/** `2026-12-01` → `December 2026`. Any day of the month gives its month. */
export function formatMonth(isoDate: string): string {
  const { monthNumber, year } = parseIsoDate(isoDate);
  return `${MONTH_NAMES[monthNumber - 1]} ${year}`;
}

/**
 * Whole tenths as a number to one decimal place: `20` → `2.0`, `-5` → `−0.5`.
 * Built from the digits, so nothing is divided.
 */
export function formatOneDecimal(tenths: number): string {
  if (!Number.isSafeInteger(tenths)) {
    throw new RangeError('Expected whole tenths');
  }
  const digits = String(Math.abs(tenths)).padStart(2, '0');
  const number = `${wholeNumber.format(Number(digits.slice(0, -1)))}.${digits.slice(-1)}`;
  return tenths < 0 ? `${MINUS}${number}` : number;
}

/** Tenths of a percent, as the API sends shares and changes: `125` → `12.5%`, `-5` → `−0.5%`. */
export function formatTenths(tenths: number): string {
  return `${formatOneDecimal(tenths)}%`;
}

/** `2028-08-01` → `Aug 2028`. Any day of the month gives its month. */
export function formatMonthShort(isoDate: string): string {
  const { monthNumber, year } = parseIsoDate(isoDate);
  return `${MONTHS[monthNumber - 1]} ${year}`;
}

/** `2026-12-01` → `Dec`, for a chart's month axis. */
export function formatMonthAbbr(isoDate: string): string {
  return MONTHS[parseIsoDate(isoDate).monthNumber - 1] ?? '';
}

/**
 * The months from one date to another: `Sep–Nov 2026`, `Nov 2026` for one month, and
 * `Nov 2026–Jan 2027` across a year's end.
 */
export function formatMonthRange(fromIso: string, toIso: string): string {
  const from = parseIsoDate(fromIso);
  const to = parseIsoDate(toIso);
  if (from.year === to.year && from.monthNumber === to.monthNumber) return formatMonthShort(toIso);
  const start = from.year === to.year ? MONTHS[from.monthNumber - 1] : formatMonthShort(fromIso);
  return `${start}${EN_DASH}${formatMonthShort(toIso)}`;
}

/** `9876543210` → `98765 43210` */
export function formatPhone(digits: string): string {
  return `${digits.slice(0, 5)} ${digits.slice(5)}`;
}

/** `Ananya Iyer` → `AI`. Works for names in any script. */
export function initials(fullName: string): string {
  const words = fullName.split(/\s+/).filter(Boolean).slice(0, 2);
  return words.map((word) => [...word][0]?.toUpperCase()).join('');
}

/** `Ananya Iyer` → `Ananya` */
export function firstName(fullName: string): string {
  return fullName.trim().split(/\s+/)[0] ?? fullName;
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
  return { day, month, monthNumber: Number(monthNumber), year };
}
