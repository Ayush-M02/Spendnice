'use client';

import { PanelLeftClose, PanelLeftOpen, Settings } from 'lucide-react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import type { ReactNode } from 'react';
import { useState } from 'react';

import { Logo } from '@/components/ui/Logo';
import { rememberChoice } from '@/lib/cookies';
import { SIDEBAR_COOKIE } from '@/lib/sidebar';

import { isOpen, MAIN_PAGES } from './navigation';
import { sidebarIconClass, sidebarItemClass, sidebarLabelClass } from './sidebarStyles';

interface SidebarProps {
  initiallyCollapsed: boolean;
  /** Drawn on the Budget link's icon, such as how many alerts need attention. */
  budgetBadge?: ReactNode;
  /** The account at the foot, under Settings: a menu with Log out. */
  account: ReactNode;
}

/** Navigation from tablets up. Tablets always get icons only; desktops can choose. */
export function Sidebar({ initiallyCollapsed, budgetBadge, account }: SidebarProps) {
  const [isCollapsed, setIsCollapsed] = useState(initiallyCollapsed);
  const CollapseIcon = isCollapsed ? PanelLeftOpen : PanelLeftClose;
  const pathname = usePathname();

  function toggle() {
    setIsCollapsed(!isCollapsed);
    rememberChoice(SIDEBAR_COOKIE, isCollapsed ? 'open' : 'collapsed');
  }

  return (
    <aside
      data-collapsed={isCollapsed}
      className="group/sidebar sticky top-0 hidden h-dvh w-18 shrink-0 flex-col gap-1 overflow-y-auto border-r border-line bg-surface px-3 py-4 md:flex lg:data-[collapsed=false]:w-61"
    >
      {/* The logo, and beside it the button that collapses the sidebar. Collapsed on a desktop,
          the button takes the logo's place; tablets always show icons, so have no button. */}
      <div className="mb-4 flex min-h-11 items-center gap-1">
        <Link
          href="/wallet"
          className="rounded-sm px-1 lg:group-data-[collapsed=true]/sidebar:hidden"
        >
          <Logo wordmarkClassName="hidden lg:group-data-[collapsed=false]/sidebar:inline" />
        </Link>
        <button
          type="button"
          aria-expanded={!isCollapsed}
          aria-label={isCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          title={isCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          onClick={toggle}
          className="ml-auto grid size-11 shrink-0 place-items-center rounded-pill text-ink-2 hover:bg-hover max-lg:hidden lg:group-data-[collapsed=true]/sidebar:mx-auto"
        >
          <CollapseIcon aria-hidden className="size-5" />
        </button>
      </div>
      <nav aria-label="Main" className="flex grow flex-col gap-1">
        {MAIN_PAGES.map(({ href, label, icon: Icon }) => (
          <SidebarLink
            key={href}
            href={href}
            title={label}
            isCurrent={isOpen(href, pathname)}
            icon={<Icon aria-hidden />}
            badge={href === '/budget' ? budgetBadge : undefined}
          >
            {label}
          </SidebarLink>
        ))}
        <hr className="mx-1 mt-auto mb-2 border-line" />
        {/* Profile opens from Settings, so it counts as Settings here. */}
        <SidebarLink
          href="/settings"
          title="Settings"
          isCurrent={isOpen('/settings', pathname) || isOpen('/profile', pathname)}
          icon={<Settings aria-hidden />}
        >
          Settings
        </SidebarLink>
        {account}
      </nav>
    </aside>
  );
}

interface SidebarLinkProps {
  href: (typeof MAIN_PAGES)[number]['href'] | '/settings';
  title: string;
  isCurrent: boolean;
  icon: ReactNode;
  badge?: ReactNode;
  children: ReactNode;
}

function SidebarLink({ href, title, isCurrent, icon, badge, children }: SidebarLinkProps) {
  return (
    <Link
      href={href}
      title={title}
      aria-current={isCurrent ? 'page' : undefined}
      className={sidebarItemClass}
    >
      <span className={sidebarIconClass}>
        {icon}
        {badge}
      </span>
      <span className={`min-w-0 ${sidebarLabelClass}`}>
        <span className="block truncate">{children}</span>
      </span>
    </Link>
  );
}
