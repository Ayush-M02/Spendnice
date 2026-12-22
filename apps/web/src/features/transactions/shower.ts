/**
 * Asks the Transactions card to open, filtered to one category, so other features can send
 * someone to the full list. The same tiny-store pattern as `opener.ts`.
 */

export interface ShowRequest {
  /** Counts up, so asking twice for the same category still opens it again. */
  seq: number;
  categoryId: string;
}

let latest: ShowRequest | null = null;
const listeners = new Set<(request: ShowRequest) => void>();

/** Open the Transactions card on this page, filtered to the category, and move to it. */
export function showTransactions(categoryId: string): void {
  latest = { seq: (latest?.seq ?? 0) + 1, categoryId };
  const request = latest;
  listeners.forEach((listener) => listener(request));
}

/** Called by the card; returns the unsubscribe. */
export function onShowTransactions(listener: (request: ShowRequest) => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}
