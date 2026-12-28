import { Banner } from '@/components/ui/Banner';

import { ResendButton } from './ResendButton';

/** Shown on every page of the app until the email address is verified. */
export function VerifyEmailBanner({ email }: { email: string }) {
  return (
    <Banner variant="warning">
      <p className="mb-2">
        Verify your email so this account stays yours. We sent a link to{' '}
        <strong className="break-all">{email}</strong>.
      </p>
      <ResendButton email={email} variant="secondary" size="sm" />
    </Banner>
  );
}
