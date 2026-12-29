'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';
import type { ReactNode } from 'react';

import { Logo } from '@/components/ui/Logo';
import type { Theme } from '@/lib/theme';
import { useThemeChoice } from '@/lib/useThemeChoice';

import { isOpen, MAIN_PAGES, PERSONAL_PAGES } from './navigation';
import { ThemeButton } from './ThemeButton';

interface TopBarProps {
  theme: Theme;
  /** The Add transaction menu and the alert bell. */
  children: ReactNode;
}

export function TopBar({ theme, children }: TopBarProps) {
  const pathname = usePathname();
  const chooseTheme = useThemeChoice();
  const page = [...MAIN_PAGES, ...PERSONAL_PAGES].find(({ href }) => isOpen(href, pathname));
  return (
    <header className="sticky top-0 z-20 flex items-center gap-1 border-b border-line bg-bg/90 px-4 py-2.5 backdrop-blur-sm md:gap-2 md:px-8">
      <Link href="/wallet" className="rounded-sm md:hidden">
        <Logo />
      </Link>
      <p className="hidden text-body-strong md:block">{page?.label}</p>
      <div className="ml-auto flex items-center gap-1 md:gap-2">
        {children}
        {/* On phones it is under More. The account is in the sidebar. */}
        <div className="hidden md:flex">
          <ThemeButton initialTheme={theme} onChoose={chooseTheme} />
        </div>
      </div>
    </header>
  );
}
