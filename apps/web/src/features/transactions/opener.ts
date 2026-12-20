/**
 * Which tab of the one Add transaction dialog is open, so buttons outside the top bar can open
 * it too. `AddTransactionMenu` draws it. The same tiny-store pattern as `lib/toast.ts`.
 */

export type AddWay = 'manual' | 'upload';

interface Opened {
  way: AddWay | null;
  /** The button that opened it, which gets the focus back if it is still on the page. */
  openedFrom: HTMLElement | null;
}

const CLOSED: Opened = { way: null, openedFrom: null };

let opened = CLOSED;
const listeners = new Set<() => void>();

export function openAddTransaction(way: AddWay, openedFrom: HTMLElement | null = null): void {
  update({ way, openedFrom });
}

export function switchAddTransaction(way: AddWay): void {
  update({ ...opened, way });
}

export function closeAddTransaction(): void {
  update({ ...opened, way: null });
}

export const addTransactionStore = {
  subscribe(listener: () => void): () => void {
    listeners.add(listener);
    return () => listeners.delete(listener);
  },
  getSnapshot: () => opened,
  getServerSnapshot: () => CLOSED,
};

function update(next: Opened): void {
  opened = next;
  listeners.forEach((listener) => listener());
}
