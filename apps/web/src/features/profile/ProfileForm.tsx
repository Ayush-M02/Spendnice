'use client';

import { useForm } from 'react-hook-form';

import type { ProfileDetails, ProfileUpdate } from '@/api';
import { HouseholdType, schemas, useProfileUpdate } from '@/api';
import { Banner } from '@/components/ui/Banner';
import { Button } from '@/components/ui/Button';
import { SelectField } from '@/components/ui/Select';
import { TextField } from '@/components/ui/TextField';
import { formResolver } from '@/lib/api/form';
import { useFormMutation } from '@/lib/api/formMutation';
import { formatPhone } from '@/lib/format';

import { HOUSEHOLD_LABELS } from './householdLabels';

interface ProfileFormProps {
  profile: ProfileDetails;
  onClose: () => void;
}

export function ProfileForm({ profile, onClose }: ProfileFormProps) {
  const form = useForm({
    resolver: formResolver(schemas.ProfileUpdateBody),
    defaultValues: {
      full_name: profile.full_name,
      phone: profile.phone ? formatPhone(profile.phone) : '',
      city: profile.city ?? '',
      household_type: profile.household_type,
    },
  });
  const save = useFormMutation(useProfileUpdate, form, {
    successMessage: 'Profile updated',
    onSuccess: onClose,
  });
  const { errors, dirtyFields } = form.formState;
  return (
    <form
      noValidate
      className="grid gap-4 md:grid-cols-2"
      onSubmit={form.handleSubmit((typed) => {
        // Only what changed, so that an edit made on another device is not undone.
        const changed = Object.entries(typed).filter(([field]) => field in dirtyFields);
        save.send({ data: Object.fromEntries(changed) as ProfileUpdate });
      })}
    >
      {save.problem && (
        <div className="md:col-span-2">
          <Banner variant="error">{save.problem.message}</Banner>
        </div>
      )}
      <TextField
        label="Full name"
        autoComplete="name"
        autoFocus
        error={errors.full_name?.message}
        {...form.register('full_name')}
      />
      <TextField
        label="Phone number (optional)"
        type="tel"
        autoComplete="tel-national"
        startText="+91"
        error={errors.phone?.message}
        {...form.register('phone')}
      />
      <TextField
        label="City (optional)"
        autoComplete="address-level2"
        error={errors.city?.message}
        {...form.register('city')}
      />
      <SelectField
        label="Which best describes you? (optional)"
        hint={
          <p className="text-small text-ink-3">
            Helps us suggest budgets and emergency-fund targets.
          </p>
        }
        error={errors.household_type?.message}
        {...form.register('household_type', {
          setValueAs: (value: HouseholdType | '' | null) => value || null,
        })}
      >
        <option value="">Choose one</option>
        {Object.values(HouseholdType).map((type) => (
          <option key={type} value={type}>
            {HOUSEHOLD_LABELS[type]}
          </option>
        ))}
      </SelectField>
      <div className="flex flex-wrap gap-3 md:col-span-2">
        <Button type="submit" loading={save.isPending}>
          Save changes
        </Button>
        <Button variant="secondary" onClick={onClose}>
          Cancel
        </Button>
      </div>
    </form>
  );
}
