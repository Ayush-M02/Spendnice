import type { TransactionSaved } from '@/api';
import { showToast } from '@/lib/toast';

/**
 * Toasts for what a save set off: the budgets it took to their warning level or over, and a
 * large expense. The API writes every word. Not for Undo, which only restores.
 */
export function announceSaveAlerts(
  saved: Pick<TransactionSaved, 'breaches' | 'large_expense'>,
  seeBudget: () => void,
): void {
  const [first, ...rest] = saved.breaches;
  const action = { label: 'See budget', onClick: seeBudget };
  if (first && rest.length === 0) {
    showToast({ variant: 'warning', title: first.title, description: first.message, action });
  } else if (first) {
    showToast({
      variant: 'warning',
      title: `${saved.breaches.length} budgets need attention`,
      description: `${first.message} ${saved.breaches.map(({ title }) => title).join(' · ')}.`,
      action,
    });
  }
  if (saved.large_expense) {
    showToast({
      variant: 'warning',
      title: saved.large_expense.title,
      description: saved.large_expense.message,
    });
  }
}
