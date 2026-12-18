'use client';

import { useState } from 'react';
import { useForm, useWatch } from 'react-hook-form';

import { schemas, useAuthSignUp } from '@/api';
import { Banner } from '@/components/ui/Banner';
import { TextField } from '@/components/ui/TextField';
import { formResolver } from '@/lib/api/form';
import { useFormMutation } from '@/lib/api/formMutation';

import { AuthForm } from './AuthForm';
import { AuthHeading } from './AuthHeading';
import { AuthLink } from './AuthLink';
import { GoogleButton } from './GoogleButton';
import { CheckEmail } from './CheckEmail';
import { NewPasswordField } from './NewPasswordField';

type Step = 'form' | 'check-email' | 'form-again';

export function SignUp({ withGoogle }: { withGoogle: boolean }) {
  const [step, setStep] = useState<Step>('form');
  const form = useForm({
    resolver: formResolver(schemas.AuthSignUpBody),
    defaultValues: { full_name: '', email: '', password: '' },
  });
  const signUp = useFormMutation(useAuthSignUp, form, { onSuccess: () => setStep('check-email') });
  const typed = useWatch({ control: form.control, name: 'password' });
  const { errors } = form.formState;

  if (step === 'check-email') {
    return (
      <CheckEmail
        email={form.getValues('email')}
        onUseDifferentEmail={() => {
          form.resetField('email');
          setStep('form-again');
        }}
      />
    );
  }
  return (
    <>
      <AuthHeading title="Create your account" takesFocus={step === 'form-again'}>
        Free, private, and ready in a minute.
      </AuthHeading>
      {signUp.problem && <Banner variant="error">{signUp.problem.message}</Banner>}
      <AuthForm
        submitLabel="Create account"
        isPending={signUp.isPending}
        onSubmit={form.handleSubmit((data) => signUp.send({ data }))}
      >
        <TextField
          label="Full name"
          autoComplete="name"
          error={errors.full_name?.message}
          {...form.register('full_name')}
        />
        <TextField
          label="Email"
          type="email"
          autoComplete="email"
          error={errors.email?.message}
          {...form.register('email')}
        />
        <NewPasswordField
          label="Password"
          typed={typed}
          error={errors.password?.message}
          {...form.register('password')}
        />
        <p className="text-small text-ink-2">
          By creating an account you agree to the{' '}
          <AuthLink href="/terms" target="_blank">
            Terms<span className="sr-only"> (opens in a new tab)</span>
          </AuthLink>{' '}
          and{' '}
          <AuthLink href="/privacy" target="_blank">
            Privacy Policy<span className="sr-only"> (opens in a new tab)</span>
          </AuthLink>
          .
        </p>
      </AuthForm>
      {withGoogle && (
        <>
          <GoogleButton keepSignedIn />
          <p className="text-small text-ink-2">
            Continuing with Google also means you agree to the Terms and Privacy Policy.
          </p>
        </>
      )}
      <p className="text-center text-ink-2">
        Already have an account? <AuthLink href="/sign-in">Sign in</AuthLink>
      </p>
    </>
  );
}
