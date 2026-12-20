'use client';

import { cva } from 'class-variance-authority';
import { X } from 'lucide-react';
import { AlertDialog, Dialog as RadixDialog } from 'radix-ui';
import type { ReactNode, RefObject } from 'react';

import { Button } from './Button';

const overlayClass = 'fixed inset-0 z-40 bg-scrim';

/** An element, or a function that picks one when the dialog closes. */
type FocusTarget = RefObject<HTMLElement | null> | (() => HTMLElement | null);

const focusOn = (target: FocusTarget) =>
  (typeof target === 'function' ? target() : target.current)?.focus();

const panel = cva('fixed z-40 flex flex-col gap-4 overflow-y-auto bg-surface p-5 shadow-pop', {
  variants: {
    position: {
      center:
        'top-1/2 left-1/2 max-h-[calc(100dvh-2rem)] w-[calc(100%-2rem)] -translate-1/2 rounded-lg',
      bottom: 'inset-x-0 bottom-0 max-h-[80dvh] rounded-t-lg pb-8',
    },
    // Only centred panels have a width; a bottom sheet spans the phone.
    width: { normal: '', wide: '' },
  },
  compoundVariants: [
    { position: 'center', width: 'normal', className: 'max-w-130' },
    { position: 'center', width: 'wide', className: 'max-w-200' },
  ],
  defaultVariants: { position: 'center', width: 'normal' },
});

interface DialogProps {
  title: string;
  /** The button that opens it, which gets the focus back afterwards. */
  trigger?: ReactNode;
  /** Without a trigger, such as a dialog opened from a menu: what gets the focus back. */
  returnFocusTo?: FocusTarget;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  /** `bottom` slides over the foot of a phone, for menus. */
  position?: 'center' | 'bottom';
  /** `wide` fits a form in two columns, such as Add transaction. */
  width?: 'normal' | 'wide';
  children: ReactNode;
}

export function Dialog({
  title,
  trigger,
  returnFocusTo,
  open,
  onOpenChange,
  position,
  width,
  children,
}: DialogProps) {
  return (
    <RadixDialog.Root open={open} onOpenChange={onOpenChange}>
      {trigger && <RadixDialog.Trigger asChild>{trigger}</RadixDialog.Trigger>}
      <RadixDialog.Portal>
        <RadixDialog.Overlay className={overlayClass} />
        <RadixDialog.Content
          aria-describedby={undefined}
          className={panel({ position, width })}
          {...(returnFocusTo && {
            onCloseAutoFocus: (event: Event) => {
              event.preventDefault();
              focusOn(returnFocusTo);
            },
          })}
        >
          <header className="flex items-center justify-between gap-3">
            <RadixDialog.Title className="text-section-title">{title}</RadixDialog.Title>
            <RadixDialog.Close
              aria-label="Close"
              className="-my-2 -mr-2 grid size-11 place-items-center rounded-pill text-ink-2 hover:bg-hover"
            >
              <X aria-hidden className="size-5" />
            </RadixDialog.Close>
          </header>
          {children}
        </RadixDialog.Content>
      </RadixDialog.Portal>
    </RadixDialog.Root>
  );
}

interface ConfirmDialogProps {
  title: string;
  children: ReactNode;
  /** The button that opens it. Leave it out and pass `open` to open it from code. */
  trigger?: ReactNode;
  /** With `onOpenChange`, the page decides when it is open, e.g. to close it once done. */
  open?: boolean;
  onOpenChange?: (open: boolean) => void;
  /** Where the focus goes afterwards when there is no trigger, or it has gone. */
  returnFocusTo?: FocusTarget;
  confirmLabel: string;
  onConfirm: () => void;
  isPending: boolean;
}

/** Asks before something that is hard to undo. Cancel has the focus. */
export function ConfirmDialog({
  title,
  children,
  trigger,
  open,
  onOpenChange,
  returnFocusTo,
  confirmLabel,
  onConfirm,
  isPending,
}: ConfirmDialogProps) {
  return (
    <AlertDialog.Root {...(open !== undefined && { open })} {...(onOpenChange && { onOpenChange })}>
      {trigger && <AlertDialog.Trigger asChild>{trigger}</AlertDialog.Trigger>}
      <AlertDialog.Portal>
        <AlertDialog.Overlay className={overlayClass} />
        <AlertDialog.Content
          className={panel()}
          {...(returnFocusTo && {
            onCloseAutoFocus: (event: Event) => {
              event.preventDefault();
              focusOn(returnFocusTo);
            },
          })}
        >
          <AlertDialog.Title className="text-section-title">{title}</AlertDialog.Title>
          <AlertDialog.Description className="text-ink-2">{children}</AlertDialog.Description>
          <div className="flex flex-wrap justify-end gap-3">
            <AlertDialog.Cancel asChild>
              <Button variant="secondary">Cancel</Button>
            </AlertDialog.Cancel>
            <Button variant="danger" loading={isPending} onClick={onConfirm}>
              {confirmLabel}
            </Button>
          </div>
        </AlertDialog.Content>
      </AlertDialog.Portal>
    </AlertDialog.Root>
  );
}
