'use client';

import type { ReactNode } from 'react';
import { useId } from 'react';

import { Toggle } from '@/components/ui/Toggle';

import { SettingsRow } from './SettingsRow';
import { useSavedPreference } from '@/lib/useSavedPreference';

interface PreferenceToggleProps {
  field: 'large_expense_alert' | 'email_monthly' | 'email_weekly' | 'email_product';
  saved: boolean;
  icon: ReactNode;
  title: string;
  description: string;
}

/** A settings row with a switch that saves itself. */
export function PreferenceToggle({
  field,
  saved,
  icon,
  title,
  description,
}: PreferenceToggleProps) {
  const descriptionId = useId();
  const [isOn, change] = useSavedPreference(
    field,
    saved,
    (now) => `${title} ${now[field] ? 'on' : 'off'}`,
  );
  return (
    <SettingsRow icon={icon} title={title} description={description} descriptionId={descriptionId}>
      <Toggle label={title} describedBy={descriptionId} checked={isOn} onChange={change} />
    </SettingsRow>
  );
}
