'use client';

import { useState } from 'react';
import { useForm, useWatch } from 'react-hook-form';
import { z } from 'zod';

import { FieldMessage, schemas, useAuthResetPassword } from '@/api';
import { Banner } from '@/components/ui/Banner';
import { ButtonLink } from '@/components/ui/Button';
import { PasswordField } from '@/components/ui/PasswordField';
import { formResolver } from '@/lib/api/form';
import { useFormMutation } from '@/lib/api/formMutation';

import { AuthForm } from './AuthForm';
import { AuthHeading } from './AuthHeading';
import { AuthMessage } from './AuthMessage';
import { NewPasswordField } from './NewPasswordField';
import { useLinkToken } from './useLinkToken';

const resetForm = schemas.AuthResetPasswordBody.pick({ password: true })
  .extend({ confirmation: z.string() })
  .refine((typed) => typed.password === typed.confirmation, {
    path: ['confirmation'],
    error: FieldMessage.PASSWORDS_DIFFER,
  });

export function ResetPassword() {
  const token = useLinkToken();
  const [result, setResult] = useState<'updated' | 'expired' | null>(null);
  const form = useForm({
    resolver: formResolver(resetForm),
    defaultValues: { password: '', confirmation: '' },
  });
  const reset = useFormMutation(useAuthResetPassword, form, {
    onSuccess: () => setResult('updated'),
    onError: (error) => {
      if (error.code !== 'LINK_EXPIRED') return false;
      setResult('expired');
      return true;
    },
  });
  const typed = useWatch({ control: form.control, name: 'password' });
  const { errors } = form.formState;

  if (result === 'updated') {
    return (
      <AuthMessage
        kind="success"
        title="Password updated"
        body="Your new password is saved and you’re signed out everywhere. Sign in to carry on."
      >
        <ButtonLink href="/sign-in">Sign in</ButtonLink>
      </AuthMessage>
    );
  }
  if (result === 'expired' || token === null) {
    return (
      <AuthMessage
        kind="problem"
        title="This link has expired"
        body="Password reset links work for 1 hour and only once. Get a fresh one below."
      >
        <ButtonLink href="/forgot-password">Reset password again</ButtonLink>
        <ButtonLink href="/sign-in" variant="secondary">
          Back to sign in
        </ButtonLink>
      </AuthMessage>
    );
  }
  return (
    <>
      <AuthHeading title="Set a new password">
        Choose a password you don’t use anywhere else.
      </AuthHeading>
      {reset.problem && <Banner variant="error">{reset.problem.message}</Banner>}
      <AuthForm
        submitLabel="Save new password"
        isPending={reset.isPending}
        onSubmit={form.handleSubmit(({ password }) => {
          if (token) reset.send({ data: { token, password } });
        })}
      >
        <NewPasswordField
          label="New password"
          typed={typed}
          error={errors.password?.message}
          {...form.register('password')}
        />
        <PasswordField
          label="Confirm new password"
          autoComplete="new-password"
          error={errors.confirmation?.message}
          {...form.register('confirmation')}
        />
        <Banner variant="info">For your safety, you’ll be signed out on all your devices.</Banner>
      </AuthForm>
    </>
  );
}
