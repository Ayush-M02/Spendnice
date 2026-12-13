import { cookies } from 'next/headers';

import { systemConfig } from '@/api';
import { ThemeToggle } from '@/components/layout/ThemeToggle';
import { Card } from '@/components/ui/Card';
import { serverApi } from '@/lib/api/server';
import { formatDate, formatFileSize } from '@/lib/format';
import { parseTheme, THEME_COOKIE } from '@/lib/theme';

/** Proves the stack works end to end. M1 replaces it with a redirect to /wallet. */
export default async function HomePage() {
  const config = await serverApi(systemConfig);
  const theme = parseTheme((await cookies()).get(THEME_COOKIE)?.value);
  return (
    <main className="mx-auto flex max-w-xl flex-col gap-6 p-4 md:p-8">
      <h1 className="text-page-title">Spendnice</h1>
      <Card title="Theme">
        <ThemeToggle initialTheme={theme} />
      </Card>
      <Card title="Limits from the API">
        <dl className="grid grid-cols-[1fr_auto] gap-x-4 gap-y-2">
          <dt className="text-ink-2">Largest statement</dt>
          <dd className="text-body-strong">{formatFileSize(config.max_statement_bytes)}</dd>
          <dt className="text-ink-2">Earliest transaction</dt>
          <dd className="text-body-strong">{formatDate(config.earliest_transaction_date)}</dd>
        </dl>
      </Card>
    </main>
  );
}
