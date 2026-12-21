'use client';

import { useState } from 'react';
import { useForm, useWatch } from 'react-hook-form';
import { z } from 'zod';

import type { Me, ProfileDetails, ProfileUpdate } from '@/api';
import { HouseholdType, schemas, useAuthChangeEmail, useProfileUpdate } from '@/api';
import { Banner } from '@/components/ui/Banner';
import { Button } from '@/components/ui/Button';
import { SelectField } from '@/components/ui/Select';
import { TextField } from '@/components/ui/TextField';
import { formResolver } from '@/lib/api/form';
import { useFormMutation } from '@/lib/api/formMutation';
import { formatPhone } from '@/lib/format';
import { showToast } from '@/lib/toast';

import { HOUSEHOLD_LABELS } from './householdLabels';

// The profile and, when the email changes, a change-email request. Each part checked by its
// own generated schema.
const profileForm = schemas.ProfileUpdateBody.extend({
  new_email: schemas.AuthChangeEmailBody.shape.new_email,
  current_password: z.string(),
});
type ProfileFormValues = z.infer<typeof profileForm>;
const PROFILE_FIELDS = ['full_name', 'phone', 'city', 'household_type'] as const;

const isSameEmail = (a: string, b: string) => a.trim().toLowerCase() === b.toLowerCase();

interface ProfileFormProps {
  user: Me;
  profile: ProfileDetails;
  onClose: () => void;
}

export function ProfileForm({ user, profile, onClose }: ProfileFormProps) {
  // As it was when the form opened. A change confirmed on another device arrives while this
  // is open, and would otherwise look like a wish to change it back.
  const [email] = useState(user.email);
  const form = useForm({
    resolver: formResolver(
      profileForm.superRefine((values, context) => {
        if (!isSameEmail(values.new_email, email) && !values.current_password) {
          context.addIssue({ code: 'custom', path: ['current_password'], input: '' });
        }
      }),
    ),
    defaultValues: {
      full_name: profile.full_name,
      phone: profile.phone ? formatPhone(profile.phone) : '',
      city: profile.city ?? '',
      household_type: profile.household_type,
      new_email: email,
      current_password: '',
    },
  });
  const save = useFormMutation(useProfileUpdate, form);
  const changeEmail = useFormMutation(useAuthChangeEmail, form);
  const finish = (emailSent: boolean) => {
    showToast({
      variant: 'success',
      title: emailSent ? 'Check your inbox to confirm your new email.' : 'Profile updated',
    });
    onClose();
  };

  const { errors, dirtyFields } = form.formState;
  const hasPassword = user.password_changed_on !== null;
  const isChangingEmail = !isSameEmail(
    useWatch({ control: form.control, name: 'new_email' }),
    email,
  );
  const problem = changeEmail.problem ?? save.problem;
  return (
    <form
      noValidate
      className="grid gap-4 md:grid-cols-2"
      onSubmit={form.handleSubmit((typed: ProfileFormValues) => {
        // Only what changed, so that an edit made on another device is not undone.
        const changed = PROFILE_FIELDS.filter((field) => field in dirtyFields).map(
          (field) => [field, typed[field]] as const,
        );
        const changes = Object.fromEntries(changed) as ProfileUpdate;
        const saveProfile = (emailSent: boolean) => {
          if (emailSent && changed.length === 0) finish(true);
          else save.send({ data: changes }, () => finish(emailSent));
        };
        if (isSameEmail(typed.new_email, email)) {
          saveProfile(false);
        } else {
          // The email first: a wrong password should stop the whole save.
          const { new_email, current_password } = typed;
          changeEmail.send({ data: { new_email, current_password } }, () => saveProfile(true));
        }
      })}
    >
      {problem && (
        <div className="md:col-span-2">
          <Banner variant="error">{problem.message}</Banner>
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
        label="Email address"
        type="email"
        autoComplete="email"
        // Changing it takes the current password, which Google-only accounts do not have yet.
        readOnly={!hasPassword}
        hint={
          <p className="text-small text-ink-3">
            {hasPassword
              ? 'We’ll send a link to confirm a new address.'
              : 'To change it, first add a password in Settings.'}
          </p>
        }
        error={errors.new_email?.message}
        {...form.register('new_email')}
      />
      {isChangingEmail && (
        <TextField
          label="Current password"
          type="password"
          autoComplete="current-password"
          hint={<p className="text-small text-ink-3">Needed to change your email.</p>}
          error={errors.current_password?.message}
          {...form.register('current_password')}
        />
      )}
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
        <Button type="submit" loading={save.isPending || changeEmail.isPending}>
          Save changes
        </Button>
        <Button variant="secondary" onClick={onClose}>
          Cancel
        </Button>
      </div>
    </form>
  );
}
