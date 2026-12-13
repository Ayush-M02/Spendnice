import '@/styles/globals.css';

import type { Metadata } from 'next';
import { DM_Sans } from 'next/font/google';
import { cookies } from 'next/headers';
import type { ReactNode } from 'react';

import { Providers } from '@/components/layout/Providers';
import { parseTheme, THEME_COOKIE, themeAttribute } from '@/lib/theme';

// next/font downloads this at build time and serves it from our own origin.
const dmSans = DM_Sans({ subsets: ['latin', 'latin-ext'], variable: '--font-dm-sans' });

export const metadata: Metadata = {
  title: { default: 'Spendnice', template: '%s · Spendnice' },
  description: 'See where your money goes.',
};

export default async function RootLayout({ children }: { children: ReactNode }) {
  const theme = parseTheme((await cookies()).get(THEME_COOKIE)?.value);
  return (
    <html lang="en-IN" data-theme={themeAttribute(theme)} className={dmSans.variable}>
      <body>
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
