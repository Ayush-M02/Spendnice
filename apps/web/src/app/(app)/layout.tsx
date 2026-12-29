import { cookies } from 'next/headers';
import type { ReactNode } from 'react';

import { BottomTabs } from '@/components/layout/BottomTabs';
import { LiveSync } from '@/components/layout/LiveSync';
import { Sidebar } from '@/components/layout/Sidebar';
import { ThemeSync } from '@/components/layout/ThemeSync';
import { TopBar } from '@/components/layout/TopBar';
import { AlertBadge, AlertBell } from '@/features/alerts';
import { VerifyEmailBanner } from '@/features/auth';
import { AccountMenu } from '@/features/settings';
import { AddTransactionMenu } from '@/features/transactions';
import { currentUser } from '@/lib/api/server';
import { isSidebarCollapsed, SIDEBAR_COOKIE } from '@/lib/sidebar';

export default async function AppLayout({ children }: { children: ReactNode }) {
  const user = await currentUser();
  const sidebar = (await cookies()).get(SIDEBAR_COOKIE)?.value;
  return (
    <div className="flex min-h-dvh">
      <a
        href="#content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:rounded-pill focus:bg-surface focus:px-5 focus:py-3 focus:text-body-strong focus:shadow-pop"
      >
        Skip to content
      </a>
      <ThemeSync savedTheme={user.theme} />
      <LiveSync />
      <Sidebar
        initiallyCollapsed={isSidebarCollapsed(sidebar)}
        budgetBadge={<AlertBadge />}
        account={<AccountMenu fullName={user.full_name} photoUrl={user.photo_url} />}
      />
      <div className="flex min-w-0 grow flex-col">
        <TopBar theme={user.theme}>
          <AddTransactionMenu />
          <AlertBell />
        </TopBar>
        {/* Phones need room at the end for the tabs. */}
        <main
          id="content"
          tabIndex={-1}
          className="mx-auto flex w-full max-w-7xl grow flex-col gap-6 px-4 pt-6 pb-24 outline-none md:px-8 md:pb-12"
        >
          {!user.is_email_verified && <VerifyEmailBanner email={user.email} />}
          {children}
        </main>
        <BottomTabs theme={user.theme} budgetBadge={<AlertBadge />} />
      </div>
    </div>
  );
}
