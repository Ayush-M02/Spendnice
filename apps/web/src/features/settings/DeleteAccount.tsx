'use client';

import { useState } from 'react';
import { useForm } from 'react-hook-form';

import { schemas, useAuthDeleteMe } from '@/api';
import { Banner } from '@/components/ui/Banner';
import { Button } from '@/components/ui/Button';
import { Dialog } from '@/components/ui/Dialog';
import { PasswordField } from '@/components/ui/PasswordField';
import { TextField } from '@/components/ui/TextField';
import { formResolver } from '@/lib/api/form';
import { useFormMutation } from '@/lib/api/formMutation';

import { NeedsPassword } from './NeedsPassword';

interface DeleteAccountProps {
  email: string;
  hasPassword: boolean;
}

export function DeleteAccount({ email, hasPassword }: DeleteAccountProps) {
  const [isOpen, setIsOpen] = useState(false);
  const close = () => setIsOpen(false);
  return (
    <Dialog
      title="Delete my account"
      open={isOpen}
      onOpenChange={setIsOpen}
      trigger={
        <Button variant="danger" size="sm">
          Delete account
        </Button>
      }
    >
      {hasPassword ? (
        <DeleteAccountForm onClose={close} />
      ) : (
        <NeedsPassword email={email} action="delete your account" onClose={close} />
      )}
    </Dialog>
  );
}

function DeleteAccountForm({ onClose }: { onClose: () => void }) {
  const form = useForm({
    resolver: formResolver(schemas.AuthDeleteMeBody),
    defaultValues: { current_password: '', confirmation: '' },
  });
  // The session ends with the account, so this goes to sign-in rather than refreshing. The
  // live signal may get there first, which is fine.
  const deletion = useFormMutation(useAuthDeleteMe, form, {
    successMessage: 'Your account has been deleted.',
    endsSession: true,
  });
  const { errors } = form.formState;
  return (
    <form
      noValidate
      className="flex flex-col gap-4"
      onSubmit={form.handleSubmit((data) => deletion.send({ data }))}
    >
      <Banner variant="warning">
        This deletes your transactions, budgets, emergency fund, receipts and profile, and signs out
        every device. It can’t be undone.
      </Banner>
      <p className="text-ink-2">
        Want a copy first? Use Export my data. Security records stay for a year, without your email.
        You can sign up again with the same email later, as a new account.
      </p>
      {deletion.problem && <Banner variant="error">{deletion.problem.message}</Banner>}
      <PasswordField
        label="Current password"
        autoComplete="current-password"
        error={errors.current_password?.message}
        {...form.register('current_password')}
      />
      <TextField
        label="Type DELETE to confirm"
        autoComplete="off"
        autoCapitalize="characters"
        spellCheck={false}
        error={errors.confirmation?.message}
        {...form.register('confirmation')}
      />
      <div className="flex flex-wrap justify-end gap-3">
        <Button variant="secondary" onClick={onClose}>
          Cancel
        </Button>
        <Button type="submit" variant="danger" loading={deletion.isPending || deletion.isSuccess}>
          Delete my account
        </Button>
      </div>
    </form>
  );
}
