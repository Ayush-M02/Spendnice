import type { PaymentMethod, Source, TransactionType } from '@/api';

export const PAYMENT_METHOD_LABELS: Record<PaymentMethod, string> = {
  upi: 'UPI',
  debit_card: 'Debit card',
  credit_card: 'Credit card',
  net_banking: 'Net banking',
  cash: 'Cash',
};

export const TYPE_LABELS: Record<TransactionType, string> = {
  expense: 'Expense',
  income: 'Income',
  transfer: 'Transfer',
};

export const SOURCE_LABELS: Record<Source, string> = {
  manual: 'Manual',
  bank_upload: 'Bank upload',
};
