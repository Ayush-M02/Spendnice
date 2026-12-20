import { CircleCheck, TriangleAlert } from 'lucide-react';
import type { ReactNode } from 'react';

import type { Me, ProfileDetails, TransactionStats } from '@/api';
import { Chip } from '@/components/ui/Chip';
import { formatCount, formatDate, formatPhone } from '@/lib/format';

import { HOUSEHOLD_LABELS } from './householdLabels';

interface ProfileDetailsListProps {
  user: Me;
  profile: ProfileDetails;
  stats: TransactionStats;
}

export function ProfileDetailsList({ user, profile, stats }: ProfileDetailsListProps) {
  return (
    <dl className="grid gap-x-6 gap-y-1 sm:grid-cols-[180px_minmax(0,1fr)] sm:gap-y-4">
      <Detail label="Full name">{profile.full_name}</Detail>
      <Detail label="Email address">
        <span className="mr-2">{user.email}</span>
        {user.is_email_verified ? (
          <Chip variant="income" icon={<CircleCheck aria-hidden className="size-3.5" />}>
            Verified
          </Chip>
        ) : (
          <Chip variant="warning" icon={<TriangleAlert aria-hidden className="size-3.5" />}>
            Not verified
          </Chip>
        )}
        {user.pending_email && (
          <span className="mt-1 block text-small font-normal text-ink-2">
            Waiting for you to confirm {user.pending_email}. Check that inbox for the link.
          </span>
        )}
      </Detail>
      <Detail label="Phone number">
        {profile.phone ? `+91 ${formatPhone(profile.phone)}` : <NotAdded />}
      </Detail>
      <Detail label="City">{profile.city ?? <NotAdded />}</Detail>
      <Detail label="Describes you as">
        {profile.household_type ? HOUSEHOLD_LABELS[profile.household_type] : <NotAdded />}
      </Detail>
      <Detail label="Account created">{formatDate(profile.member_since)}</Detail>
      {/* Once there is something to count (PRODUCT_SPEC §8). */}
      {stats.transactions_recorded > 0 && (
        <>
          <Detail label="Transactions recorded">{formatCount(stats.transactions_recorded)}</Detail>
          <Detail label="Months tracked">{formatCount(stats.months_tracked)}</Detail>
        </>
      )}
    </dl>
  );
}

function Detail({ label, children }: { label: string; children: ReactNode }) {
  return (
    <>
      <dt className="text-ink-2">{label}</dt>
      <dd className="font-medium break-words max-sm:mb-3">{children}</dd>
    </>
  );
}

function NotAdded() {
  return <span className="font-normal text-ink-3">Not added</span>;
}
