/** Calendar dates as the API sends them: `YYYY-MM-DD`. Display them with `formatDate`. */

// en-CA writes dates as YYYY-MM-DD.
const isoFormatters = new Map<string, Intl.DateTimeFormat>();

/**
 * Today's date in a time zone, such as the user's `Asia/Kolkata`, for a form's default.
 * The API still decides what is allowed.
 */
export function todayIn(timeZone: string, now: Date = new Date()): string {
  let formatter = isoFormatters.get(timeZone);
  if (!formatter) {
    formatter = new Intl.DateTimeFormat('en-CA', {
      timeZone,
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
    });
    isoFormatters.set(timeZone, formatter);
  }
  return formatter.format(now);
}
