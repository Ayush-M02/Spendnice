'use client';

import { PanelLeftClose, PanelLeftOpen } from 'lucide-react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import type { ReactNode } from 'react';
import { useState } from 'react';

import { Avatar } from '@/components/ui/Avatar';
import { Logo } from '@/components/ui/Logo';
import { rememberChoice } from '@/lib/cookies';
import { SIDEBAR_COOKIE } from '@/lib/sidebar';

import { isOpen, MAIN_PAGES, PERSONAL_PAGES } from './navigation';

const itemClass =
  'flex min-h-11 w-full items-center gap-3 rounded-pill px-3.5 font-medium text-ink-2 hover:bg-hover aria-[current=page]:bg-brand-weak aria-[current=page]:font-semibold aria-[current=page]:text-brand';
// Hidden from sight, but not from screen readers, while only icons show.
const labelClass = 'sr-only lg:group-data-[collapsed=false]/sidebar:not-sr-only';

interface SidebarProps {
  fullName: string;
  photoUrl: string | null;
  initiallyCollapsed: boolean;
  /** Drawn on the Budget link's icon, such as how many alerts need attention. */
  budgetBadge?: ReactNode;
}

/** Navigation from tablets up. Tablets always get icons only; desktops can choose. */
export function Sidebar({ fullName, photoUrl, initiallyCollapsed, budgetBadge }: SidebarProps) {
  const [isCollapsed, setIsCollapsed] = useState(initiallyCollapsed);
  const CollapseIcon = isCollapsed ? PanelLeftOpen : PanelLeftClose;

  function toggle() {
    setIsCollapsed(!isCollapsed);
    rememberChoice(SIDEBAR_COOKIE, isCollapsed ? 'open' : 'collapsed');
  }

  return (
    <aside
      data-collapsed={isCollapsed}
      className="group/sidebar sticky top-0 hidden h-dvh w-18 shrink-0 flex-col gap-1 overflow-y-auto border-r border-line bg-surface px-3 py-4 md:flex lg:data-[collapsed=false]:w-61"
    >
      <Link href="/wallet" className="mb-4 rounded-sm px-1">
        <Logo wordmarkClassName="hidden lg:group-data-[collapsed=false]/sidebar:inline" />
      </Link>
      <nav aria-label="Main" className="flex grow flex-col gap-1">
        {MAIN_PAGES.map(({ href, label, icon: Icon }) => (
          <SidebarLink
            key={href}
            href={href}
            title={label}
            icon={<Icon aria-hidden />}
            badge={href === '/budget' ? budgetBadge : undefined}
          >
            {label}
          </SidebarLink>
        ))}
        <button
          type="button"
          aria-expanded={!isCollapsed}
          title={isCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          onClick={toggle}
          className={`${itemClass} mt-auto max-lg:hidden`}
        >
          <CollapseIcon aria-hidden className="size-5 shrink-0" />
          <span className={labelClass}>{isCollapsed ? 'Expand sidebar' : 'Collapse'}</span>
        </button>
        <hr className="mx-1 my-2 border-line max-lg:mt-auto" />
        {PERSONAL_PAGES.map(({ href, label, icon: Icon }) => (
          <SidebarLink
            key={href}
            href={href}
            title={label}
            icon={
              href === '/profile' ? (
                <Avatar fullName={fullName} photoUrl={photoUrl} size="sm" />
              ) : (
                <Icon aria-hidden />
              )
            }
          >
            {href === '/profile' ? (
              <>
                <span className="sr-only">Profile: </span>
                {fullName}
              </>
            ) : (
              label
            )}
          </SidebarLink>
        ))}
      </nav>
    </aside>
  );
}

interface SidebarLinkProps {
  href: (typeof MAIN_PAGES | typeof PERSONAL_PAGES)[number]['href'];
  title: string;
  icon: ReactNode;
  badge?: ReactNode;
  children: ReactNode;
}

function SidebarLink({ href, title, icon, badge, children }: SidebarLinkProps) {
  const isCurrent = isOpen(href, usePathname());
  return (
    <Link
      href={href}
      title={title}
      aria-current={isCurrent ? 'page' : undefined}
      className={itemClass}
    >
      <span className="relative -mx-1.5 grid size-8 shrink-0 place-items-center [&>svg]:size-5">
        {icon}
        {badge}
      </span>
      <span className={`min-w-0 ${labelClass}`}>
        <span className="block truncate">{children}</span>
      </span>
    </Link>
  );
}
