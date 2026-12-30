'use client';

import { LogOut as LogOutIcon } from 'lucide-react';
import { useRef, useState } from 'react';

import {
  sidebarIconClass,
  sidebarItemClass,
  sidebarLabelClass,
} from '@/components/layout/sidebarStyles';
import { Avatar } from '@/components/ui/Avatar';
import { Menu, MenuItem } from '@/components/ui/Menu';

import { LogOutDialog } from './LogOut';

interface AccountMenuProps {
  fullName: string;
  photoUrl: string | null;
}

/** The account at the foot of the sidebar: it opens a menu with Log out, and nothing else. */
export function AccountMenu({ fullName, photoUrl }: AccountMenuProps) {
  const button = useRef<HTMLButtonElement>(null);
  const [isConfirming, setIsConfirming] = useState(false);
  return (
    <>
      <Menu
        side="right"
        align="end"
        width="narrow"
        trigger={
          <button ref={button} type="button" title={fullName} className={sidebarItemClass}>
            <span className={sidebarIconClass}>
              <Avatar fullName={fullName} photoUrl={photoUrl} size="sm" />
            </span>
            <span className={`min-w-0 text-left ${sidebarLabelClass}`}>
              <span className="sr-only">Account: </span>
              <span className="block truncate">{fullName}</span>
            </span>
          </button>
        }
      >
        <MenuItem
          icon={<LogOutIcon aria-hidden className="size-5" />}
          title="Log out"
          onSelect={() => setIsConfirming(true)}
        />
      </Menu>
      {/* Outside the menu, which is gone by the time it opens. */}
      <LogOutDialog open={isConfirming} onOpenChange={setIsConfirming} returnFocusTo={button} />
    </>
  );
}
