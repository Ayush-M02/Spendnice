import { cookies } from 'next/headers';
import type { ReactNode } from 'react';

import { ThemeButton } from '@/components/layout/ThemeButton';
import { SidePanel } from '@/features/auth';
import { parseTheme, THEME_COOKIE } from '@/lib/theme';

export default async function AuthLayout({ children }: { children: ReactNode }) {
  const theme = parseTheme((await cookies()).get(THEME_COOKIE)?.value);
  return (
    <div className="grid min-h-dvh min-[900px]:grid-cols-2">
      <SidePanel />
      <div className="relative flex flex-col items-center px-4 pt-15 pb-10 min-[900px]:justify-center">
        <div className="absolute top-3 right-3">
          <ThemeButton initialTheme={theme} />
        </div>
        {children}
      </div>
    </div>
  );
}
