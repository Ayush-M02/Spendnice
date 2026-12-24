'use client';

import { CircleAlert, CircleCheck, Info, TriangleAlert, X } from 'lucide-react';
import { Toast } from 'radix-ui';
import { useSyncExternalStore } from 'react';

import type { ToastMessage } from '@/lib/toast';
import { dismissToast, toastStore } from '@/lib/toast';

const VARIANTS = {
  success: { icon: CircleCheck, color: 'text-income' },
  error: { icon: CircleAlert, color: 'text-expense' },
  warning: { icon: TriangleAlert, color: 'text-warning' },
  info: { icon: Info, color: 'text-brand' },
} as const;

const DURATION_MS = 6000;

/** Draws every toast raised with `showToast`, above the tabs on phones. Rendered once, in the root layout. */
export function Toaster() {
  const toasts = useSyncExternalStore(
    toastStore.subscribe,
    toastStore.getSnapshot,
    toastStore.getServerSnapshot,
  );
  return (
    <Toast.Provider duration={DURATION_MS} swipeDirection="down">
      {toasts.map((toast) => (
        <ToastItem key={toast.id} toast={toast} />
      ))}
      <Toast.Viewport className="fixed inset-x-4 bottom-20 z-50 mx-auto flex max-w-md flex-col gap-2 md:right-6 md:bottom-4 md:left-auto md:mx-0" />
    </Toast.Provider>
  );
}

function ToastItem({ toast }: { toast: ToastMessage }) {
  const { icon: Icon, color } = VARIANTS[toast.variant];
  return (
    <Toast.Root
      type={toast.variant === 'error' ? 'foreground' : 'background'}
      onOpenChange={(open) => {
        if (!open) dismissToast(toast.id);
      }}
      className="flex items-center gap-3 rounded-md bg-surface py-2 pr-2 pl-4 text-ink shadow-pop"
    >
      <Icon aria-hidden className={`size-5 shrink-0 ${color}`} />
      <div className="flex grow flex-col gap-0.5 py-1">
        <Toast.Title className={toast.description ? 'text-body-strong' : ''}>
          {toast.title}
        </Toast.Title>
        {toast.description && (
          <Toast.Description className="text-small text-ink-2">
            {toast.description}
          </Toast.Description>
        )}
      </div>
      {toast.action && (
        <Toast.Action
          altText={toast.action.label}
          onClick={toast.action.onClick}
          className="min-h-11 rounded-pill px-3 text-body-strong text-brand hover:bg-hover"
        >
          {toast.action.label}
        </Toast.Action>
      )}
      <Toast.Close
        aria-label="Dismiss"
        className="grid size-11 shrink-0 place-items-center rounded-pill text-ink-2 hover:bg-hover"
      >
        <X aria-hidden className="size-4" />
      </Toast.Close>
    </Toast.Root>
  );
}
