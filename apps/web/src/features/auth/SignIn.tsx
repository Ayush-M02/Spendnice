'use client';

import { useQueryClient } from '@tanstack/react-query';
import { useRouter } from 'next/navigation';
import { useForm, useWatch } from 'react-hook-form';

import { schemas, useAuthSignIn } from '@/api';
import { Banner } from '@/components/ui/Banner';
import { PasswordField } from '@/components/ui/PasswordField';
import { TextField } from '@/components/ui/TextField';
import { formResolver } from '@/lib/api/form';
import { useFormMutation } from '@/lib/api/formMutation';

import { AuthForm } from './AuthForm';
import { AuthHeading } from './AuthHeading';
import { AuthLink } from './AuthLink';
import type { GoogleProblem } from './GoogleButton';
import { GOOGLE_PROBLEMS, GoogleButton } from './GoogleButton';

interface SignInProps {
  withGoogle: boolean;
  /** Why Google sent the person back here, if it did. */
  googleProblem?: GoogleProblem | undefined;
}

export function SignIn({ withGoogle, googleProblem }: SignInProps) {
  const router = useRouter();
  const queryClient = useQueryClient();
  const form = useForm({
    resolver: formResolver(schemas.AuthSignInBody),
    defaultValues: {
      email: '',
      password: '',
      keep_signed_in: schemas.authSignInBodyKeepSignedInDefault,
    },
  });
  const signIn = useFormMutation(useAuthSignIn, form, {
    onSuccess: () => {
      // Nothing loaded for whoever was here before may show.
      queryClient.clear();
      router.replace('/wallet');
    },
  });
  const { errors } = form.formState;
  const keepSignedIn = useWatch({ control: form.control, name: 'keep_signed_in' });
  const isLimited = signIn.problem?.code === 'RATE_LIMITED';

  return (
    <>
      <AuthHeading title="Welcome back">Sign in to see where your money went.</AuthHeading>
      {googleProblem && !signIn.problem && (
        <Banner variant="error">{GOOGLE_PROBLEMS[googleProblem]}</Banner>
      )}
      {signIn.problem && (
        <Banner variant={isLimited ? 'warning' : 'error'}>
          {signIn.problem.message}
          {isLimited && (
            <>
              {' '}
              You can also <AuthLink href="/forgot-password">reset your password</AuthLink>.
            </>
          )}
        </Banner>
      )}
      <AuthForm
        submitLabel="Sign in"
        isPending={signIn.isPending}
        onSubmit={form.handleSubmit((data) => signIn.send({ data }))}
      >
        <TextField
          label="Email"
          type="email"
          autoComplete="email"
          error={errors.email?.message}
          {...form.register('email')}
        />
        <PasswordField
          label="Password"
          autoComplete="current-password"
          error={errors.password?.message}
          {...form.register('password')}
        />
        <div className="flex flex-wrap items-center justify-between gap-x-3 text-ink-2">
          <label className="flex min-h-11 cursor-pointer items-center gap-2">
            <input
              type="checkbox"
              className="size-4.5 accent-brand"
              {...form.register('keep_signed_in')}
            />
            Keep me signed in
          </label>
          <AuthLink href="/forgot-password">Forgot password?</AuthLink>
        </div>
      </AuthForm>
      {withGoogle && <GoogleButton keepSignedIn={keepSignedIn !== false} />}
      <p className="text-center text-ink-2">
        New to Spendnice? <AuthLink href="/sign-up">Create an account</AuthLink>
      </p>
    </>
  );
}
