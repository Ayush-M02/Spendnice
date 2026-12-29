import {
  CalendarDays,
  Download,
  IndianRupee,
  KeyRound,
  LogOut as LogOutIcon,
  UserRound,
  Mail,
  Trash2,
} from 'lucide-react';

import type { Me, PreferencesDetails } from '@/api';
import { ButtonLink } from '@/components/ui/Button';
import { Chip } from '@/components/ui/Chip';
import { formatDate } from '@/lib/format';

import { AddPassword } from './AddPassword';
import { ChangePassword } from './ChangePassword';
import { DeleteAccount } from './DeleteAccount';
import { ExportData } from './ExportData';
import { LogOut } from './LogOut';
import { NotificationSettings } from './NotificationSettings';
import { PreferenceToggle } from './PreferenceToggle';
import { SettingsRow } from './SettingsRow';
import { SettingsSection } from './SettingsSection';
import { ThemePicker } from './ThemePicker';

interface SettingsProps {
  user: Me;
  preferences: PreferencesDetails;
}

/** Support joins once there is a support address. */
export function Settings({ user, preferences }: SettingsProps) {
  const hasPassword = user.password_changed_on !== null;
  return (
    <div className="rounded-lg bg-surface p-5 shadow-card md:p-8">
      <SettingsSection title="Appearance" description="Choose how Spendnice looks.">
        <ThemePicker savedTheme={preferences.theme} />
      </SettingsSection>
      <SettingsSection title="Account" description="Your profile, password and email preferences.">
        <SettingsRow
          icon={<UserRound />}
          title="Profile"
          description="Your photo, name and household details"
        >
          <ButtonLink href="/profile" variant="secondary" size="sm">
            Open
          </ButtonLink>
        </SettingsRow>
        <SettingsRow
          icon={<KeyRound />}
          title="Password"
          description={
            user.password_changed_on
              ? `Last changed ${formatDate(user.password_changed_on)}`
              : 'You sign in with Google. Add a password to sign in with your email too.'
          }
        >
          {user.password_changed_on ? <ChangePassword /> : <AddPassword email={user.email} />}
        </SettingsRow>
        <h3 className="mt-4 text-body-strong">Email preferences</h3>
        <PreferenceToggle
          field="email_monthly"
          saved={preferences.email_monthly}
          icon={<Mail />}
          title="Monthly money report"
          description="A summary of spending, budgets and savings on the 1st"
        />
        <PreferenceToggle
          field="email_weekly"
          saved={preferences.email_weekly}
          icon={<Mail />}
          title="Weekly spending digest"
          description="Every Monday morning"
        />
        <PreferenceToggle
          field="email_product"
          saved={preferences.email_product}
          icon={<Mail />}
          title="Product updates"
          description="New features, at most once a month"
        />
      </SettingsSection>
      <SettingsSection title="Notifications" description="Budget alerts and their tone.">
        <NotificationSettings preferences={preferences} />
      </SettingsSection>
      <SettingsSection title="Region" description="Set for India.">
        <SettingsRow icon={<IndianRupee />} title="Currency" description="Indian Rupee">
          <Chip variant="neutral">₹ INR</Chip>
        </SettingsRow>
        <SettingsRow
          icon={<CalendarDays />}
          title="Date and number format"
          description="Dates as 11 Dec 2026, numbers as 1,50,000"
        >
          <Chip variant="neutral">DD MMM YYYY</Chip>
        </SettingsRow>
      </SettingsSection>
      <SettingsSection
        title="Account actions"
        description="Sign out, take a copy of your data, or delete your account."
      >
        <SettingsRow
          icon={<LogOutIcon />}
          title="Log out"
          description="You will need your password to sign in again"
        >
          <LogOut />
        </SettingsRow>
        <SettingsRow
          icon={<Download />}
          title="Export my data"
          description="A ZIP of everything Spendnice keeps about you"
        >
          <ExportData email={user.email} hasPassword={hasPassword} />
        </SettingsRow>
        <SettingsRow
          icon={<Trash2 />}
          title="Delete my account"
          description="Deletes your account and data for good"
        >
          <DeleteAccount email={user.email} hasPassword={hasPassword} />
        </SettingsRow>
      </SettingsSection>
    </div>
  );
}
