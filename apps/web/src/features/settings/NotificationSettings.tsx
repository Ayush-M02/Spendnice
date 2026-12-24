'use client';

import { Bell, Gauge, Smile, TriangleAlert } from 'lucide-react';
import { useId } from 'react';

import type { PreferencesDetails } from '@/api';
import { WarnThreshold } from '@/api';
import { Segmented } from '@/components/ui/Segmented';
import { Select } from '@/components/ui/Select';
import { Toggle } from '@/components/ui/Toggle';
import { formatINR } from '@/lib/format';

import { PreferenceToggle } from './PreferenceToggle';
import { SettingsRow } from './SettingsRow';
import { useSavedPreference } from '@/lib/useSavedPreference';

const TONES = [
  { value: 'humorous', label: 'Humorous' },
  { value: 'serious', label: 'Serious' },
] as const;
const THRESHOLDS = Object.values(WarnThreshold);

export function NotificationSettings({ preferences }: { preferences: PreferencesDetails }) {
  const alertsId = useId();
  const thresholdId = useId();
  const [hasAlerts, setAlerts] = useSavedPreference(
    'alerts_enabled',
    preferences.alerts_enabled,
    (now) => (now.alerts_enabled ? 'Budget alerts on' : 'Budget alerts off'),
  );
  const [isHumorous, setHumorous] = useSavedPreference(
    'humour_enabled',
    preferences.humour_enabled,
    'Alert tone saved',
  );
  const [threshold, setThreshold] = useSavedPreference(
    'warn_threshold_pct',
    preferences.warn_threshold_pct,
    'Early warning saved',
  );
  return (
    <>
      <SettingsRow
        icon={<Bell />}
        title="Budget alerts"
        description="Notify me when a budget is close to or over its limit"
        descriptionId={alertsId}
      >
        <Toggle
          label="Budget alerts"
          describedBy={alertsId}
          checked={hasAlerts}
          onChange={setAlerts}
        />
      </SettingsRow>
      <SettingsRow
        icon={<Smile />}
        title="Alert tone"
        description="Friendly humour, or plain and serious"
      >
        <Segmented
          label="Alert tone"
          value={isHumorous ? 'humorous' : 'serious'}
          options={TONES}
          onChange={(tone) => setHumorous(tone === 'humorous')}
          disabled={!hasAlerts}
        />
      </SettingsRow>
      <SettingsRow
        icon={<Gauge />}
        title="Warn me at"
        description="Share of a budget that triggers an early warning"
        descriptionId={thresholdId}
      >
        <Select
          aria-label="Warn me at"
          aria-describedby={thresholdId}
          value={threshold}
          disabled={!hasAlerts}
          onChange={(event) => {
            const chosen = THRESHOLDS.find((pct) => String(pct) === event.target.value);
            if (chosen) setThreshold(chosen);
          }}
        >
          {THRESHOLDS.map((pct) => (
            <option key={pct} value={pct}>
              {pct}% used
            </option>
          ))}
        </Select>
      </SettingsRow>
      <PreferenceToggle
        field="large_expense_alert"
        saved={preferences.large_expense_alert}
        icon={<TriangleAlert />}
        title="Large expense alert"
        description={`Tell me about any single expense above ${formatINR(preferences.large_expense_paise)}`}
      />
    </>
  );
}
