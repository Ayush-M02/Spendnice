'use client';

import { useState } from 'react';
import { useForm } from 'react-hook-form';

import { schemas, useAuthForgotPassword } from '@/api';
import { Banner } from '@/components/ui/Banner';
import { ButtonLink } from '@/components/ui/Button';
import { TextField } from '@/components/ui/TextField';
import { formResolver } from '@/lib/api/form';
import { useFormMutation } from '@/lib/api/formMutation';

import { AuthForm } from './AuthForm';
import { AuthHeading } from './AuthHeading';
import { AuthLink } from './AuthLink';
import { AuthMessage } from './AuthMessage';

export function ForgotPassword() {
  const [isSent, setIsSent] = useState(false);
  const form = useForm({
    resolver: formResolver(schemas.AuthForgotPasswordBody),
    defaultValues: { email: '' },
  });
  const request = useFormMutation(useAuthForgotPassword, form, {
    onSuccess: () => setIsSent(true),
  });

  if (isSent) {
    return (
      <AuthMessage
        kind="mail"
        title="Check your email"
        body={
          <>
            If an account exists for <strong className="text-ink">{form.getValues('email')}</strong>
            , we’ve sent a link to reset your password. It works for 1 hour.
          </>
        }
      >
        <ButtonLink href="/sign-in" variant="secondary">
          Back to sign in
        </ButtonLink>
      </AuthMessage>
    );
  }
  return (
    <>
      <AuthHeading title="Forgot your password?">
        Enter your email and we’ll send you a link to set a new one.
      </AuthHeading>
      {request.problem && <Banner variant="error">{request.problem.message}</Banner>}
      <AuthForm
        submitLabel="Send reset link"
        isPending={request.isPending}
        onSubmit={form.handleSubmit((data) => request.send({ data }))}
      >
        <TextField
          label="Email"
          type="email"
          autoComplete="email"
          error={form.formState.errors.email?.message}
          {...form.register('email')}
        />
      </AuthForm>
      <p className="text-center">
        <AuthLink href="/sign-in">Back to sign in</AuthLink>
      </p>
    </>
  );
}
