/** A tiny store, so code outside React's tree can raise toasts. `Toaster` draws them. */

export interface ToastMessage {
  id: number;
  variant: 'success' | 'error' | 'warning' | 'info';
  title: string;
  /** A second line, such as what a budget alert says. */
  description?: string;
  action?: { label: string; onClick: () => void };
  /** Still shown after sign-out, such as "Your account has been deleted". */
  outlivesSession?: boolean;
}

const NONE: readonly ToastMessage[] = [];

let toasts = NONE;
let nextId = 1;
const listeners = new Set<() => void>();

export function showToast(toast: Omit<ToastMessage, 'id'>): void {
  update([...toasts, { ...toast, id: nextId++ }]);
}

export function dismissToast(id: number): void {
  update(toasts.filter((toast) => toast.id !== id));
}

/** Drop the toasts that belong to whoever is signing out. */
export function clearToasts(): void {
  update(toasts.filter((toast) => toast.outlivesSession));
}

export const toastStore = {
  subscribe(listener: () => void): () => void {
    listeners.add(listener);
    return () => listeners.delete(listener);
  },
  getSnapshot: () => toasts,
  getServerSnapshot: () => NONE,
};

function update(next: readonly ToastMessage[]): void {
  toasts = next;
  listeners.forEach((listener) => listener());
}
