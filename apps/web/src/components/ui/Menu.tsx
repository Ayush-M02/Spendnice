'use client';

import { DropdownMenu } from 'radix-ui';
import type { ReactNode } from 'react';

/** The panel under a menu or a bell. Each sets its own width. */
export const popoverClass =
  'z-30 max-w-[calc(100vw-1rem)] rounded-md border border-line bg-surface p-2 shadow-pop';

interface MenuProps {
  trigger: ReactNode;
  children: ReactNode;
  /** Where the panel opens beside the trigger: under it unless told otherwise. */
  side?: 'bottom' | 'top' | 'right';
  align?: 'start' | 'end';
  /** `narrow` for a menu of a short item or two. */
  width?: 'default' | 'narrow';
}

export function Menu({
  trigger,
  children,
  side = 'bottom',
  align = 'end',
  width = 'default',
}: MenuProps) {
  return (
    <DropdownMenu.Root modal={false}>
      <DropdownMenu.Trigger asChild>{trigger}</DropdownMenu.Trigger>
      <DropdownMenu.Portal>
        <DropdownMenu.Content
          side={side}
          align={align}
          sideOffset={8}
          collisionPadding={8}
          className={`${popoverClass} ${width === 'narrow' ? 'w-48' : 'w-76'}`}
        >
          {children}
        </DropdownMenu.Content>
      </DropdownMenu.Portal>
    </DropdownMenu.Root>
  );
}

interface MenuItemProps {
  icon: ReactNode;
  title: string;
  /** Beside the title, such as a "Coming soon" chip. */
  badge?: ReactNode;
  description?: string;
  onSelect: () => void;
}

export function MenuItem({ icon, title, badge, description, onSelect }: MenuItemProps) {
  return (
    <DropdownMenu.Item
      onSelect={onSelect}
      className="flex min-h-11 cursor-pointer items-center gap-3 rounded-sm px-3 py-2 data-[highlighted]:bg-hover"
    >
      <span className="text-brand">{icon}</span>
      <span>
        <span className="flex flex-wrap items-center gap-2 text-body-strong">
          {title}
          {badge}
        </span>
        {description && <span className="block text-small text-ink-2">{description}</span>}
      </span>
    </DropdownMenu.Item>
  );
}
