import Link from 'next/link';

import { Card } from '@/components/ui/Card';

export default function NotFound() {
  return (
    <main className="mx-auto max-w-xl p-4 md:p-8">
      <Card title="We can’t find that page">
        <p className="mb-4 text-ink-2">The link may be old, or the address may have a typo.</p>
        <Link href="/" className="text-body-strong text-brand underline">
          Go to Spendnice
        </Link>
      </Card>
    </main>
  );
}
