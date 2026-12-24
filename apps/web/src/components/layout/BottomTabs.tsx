'use client';

import { Ellipsis } from 'lucide-react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import type { ReactNode } from 'react';
import { useState } from 'react';

import { Dialog } from '@/components/ui/Dialog';
import type { Theme } from '@/lib/theme';
import { useThemeChoice } from '@/lib/useThemeChoice';

import { isOpen, MAIN_PAGES, PERSONAL_PAGES } from './navigation';
import { useOtherTheme } from './useOtherTheme';

const tabClass =
  'flex min-h-14 flex-col items-center justify-center gap-1 text-label text-ink-2 aria-[current=page]:text-brand [&>svg]:size-5';
const rowClass =
  'flex min-h-12 w-full items-center gap-3 rounded-sm px-3 text-body-strong hover:bg-hover [&>svg]:size-5 [&>svg]:text-ink-2';

/** Navigation on phones. */
export function BottomTabs({ theme, budgetBadge }: { theme: Theme; budgetBadge?: ReactNode }) {
  const pathname = usePathname();
  const [isMoreOpen, setIsMoreOpen] = useState(false);
  const isPersonal = PERSONAL_PAGES.some(({ href }) => isOpen(href, pathname));
  return (
    <nav
      aria-label="Main"
      className="fixed inset-x-0 bottom-0 z-20 grid grid-cols-3 border-t border-line bg-surface md:hidden"
    >
      {MAIN_PAGES.map(({ href, label, icon: Icon }) => (
        <Link
          key={href}
          href={href}
          aria-current={isOpen(href, pathname) ? 'page' : undefined}
          className={tabClass}
        >
          <span className="relative">
            <Icon aria-hidden className="size-5" />
            {href === '/budget' && budgetBadge}
          </span>
          {label}
        </Link>
      ))}
      <Dialog
        title="More"
        position="bottom"
        open={isMoreOpen}
        onOpenChange={setIsMoreOpen}
        trigger={
          <button type="button" aria-current={isPersonal ? 'page' : undefined} className={tabClass}>
            <Ellipsis aria-hidden />
            More
          </button>
        }
      >
        <div className="flex flex-col gap-1">
          {PERSONAL_PAGES.map(({ href, label, icon: Icon }) => (
            <Link key={href} href={href} onClick={() => setIsMoreOpen(false)} className={rowClass}>
              <Icon aria-hidden />
              {label}
            </Link>
          ))}
          <ThemeRow theme={theme} />
        </div>
      </Dialog>
    </nav>
  );
}

function ThemeRow({ theme }: { theme: Theme }) {
  const { other, icon: Icon } = useOtherTheme(theme);
  const chooseTheme = useThemeChoice();
  return (
    <button type="button" onClick={() => chooseTheme(other)} className={rowClass}>
      <Icon aria-hidden />
      {other === 'dark' ? 'Dark theme' : 'Light theme'}
    </button>
  );
}
