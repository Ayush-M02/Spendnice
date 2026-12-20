'use client';

import { PencilLine } from 'lucide-react';
import Link from 'next/link';
import { useState } from 'react';

import type { Me, ProfileDetails, TransactionStats } from '@/api';
import { PageHeader } from '@/components/layout/PageHeader';
import { Avatar } from '@/components/ui/Avatar';
import { Button } from '@/components/ui/Button';

import { HOUSEHOLD_LABELS } from './householdLabels';
import { ProfileDetailsList } from './ProfileDetailsList';
import { PhotoButtons } from './PhotoButtons';
import { ProfileForm } from './ProfileForm';

interface ProfileProps {
  user: Me;
  profile: ProfileDetails;
  stats: TransactionStats;
  maxPhotoBytes: number;
}

/** Personal details, which turn into a form to edit them. */
export function Profile({ user, profile, stats, maxPhotoBytes }: ProfileProps) {
  const [mode, setMode] = useState<'opened' | 'editing' | 'edited'>('opened');
  const isEditing = mode === 'editing';
  const household = profile.household_type && HOUSEHOLD_LABELS[profile.household_type];
  return (
    <>
      <PageHeader
        title="Profile"
        action={
          !isEditing && (
            <Button
              icon={<PencilLine aria-hidden className="size-4" />}
              // Closing the form would otherwise leave the keyboard nowhere.
              autoFocus={mode === 'edited'}
              onClick={() => setMode('editing')}
            >
              Edit profile
            </Button>
          )
        }
      >
        Your personal details. App preferences are in{' '}
        <Link href="/settings" className="text-ink underline">
          Settings
        </Link>
        .
      </PageHeader>
      <section
        aria-label="Personal details"
        className="flex max-w-4xl flex-col gap-6 rounded-lg bg-surface p-5 shadow-card md:p-8"
      >
        <div className="flex flex-wrap items-center gap-5">
          <Avatar fullName={profile.full_name} photoUrl={profile.photo_url} size="lg" />
          <div className="min-w-0 flex-1">
            <h2 className="text-figure break-words">{profile.full_name}</h2>
            <p className="text-ink-2">{[household, profile.city].filter(Boolean).join(' · ')}</p>
          </div>
          {isEditing && (
            <PhotoButtons hasPhoto={profile.photo_url !== null} maxBytes={maxPhotoBytes} />
          )}
        </div>
        {isEditing ? (
          <ProfileForm user={user} profile={profile} onClose={() => setMode('edited')} />
        ) : (
          <ProfileDetailsList user={user} profile={profile} stats={stats} />
        )}
      </section>
    </>
  );
}
