'use client';

import { useState } from 'react';
import { useForm, useWatch } from 'react-hook-form';
import { z } from 'zod';

import { FieldMessage, schemas, useAuthChangePassword } from '@/api';
import { Banner } from '@/components/ui/Banner';
import { Button } from '@/components/ui/Button';
import { Dialog } from '@/components/ui/Dialog';
import { PasswordField } from '@/components/ui/PasswordField';
import { NewPasswordField } from '@/features/auth';
import { formResolver } from '@/lib/api/form';
import { useFormMutation } from '@/lib/api/formMutation';

const changeForm = schemas.AuthChangePasswordBody.extend({ confirmation: z.string() }).refine(
  (typed) => typed.new_password === typed.confirmation,
  { path: ['confirmation'], error: FieldMessage.PASSWORDS_DIFFER },
);

export function ChangePassword() {
  const [isOpen, setIsOpen] = useState(false);
  return (
    <Dialog
      title="Change password"
      open={isOpen}
      onOpenChange={setIsOpen}
      trigger={
        <Button variant="secondary" size="sm">
          Change password
        </Button>
      }
    >
      {/* Closing the dialog removes the form, and with it what was typed. */}
      <ChangePasswordForm onClose={() => setIsOpen(false)} />
    </Dialog>
  );
}

function ChangePasswordForm({ onClose }: { onClose: () => void }) {
  const form = useForm({
    resolver: formResolver(changeForm),
    defaultValues: { current_password: '', new_password: '', confirmation: '' },
  });
  const change = useFormMutation(useAuthChangePassword, form, {
    successMessage: 'Password updated. Your other devices are signed out.',
    onSuccess: onClose,
  });
  const typed = useWatch({ control: form.control, name: 'new_password' });
  const { errors } = form.formState;
  return (
    <form
      noValidate
      className="flex flex-col gap-4"
      onSubmit={form.handleSubmit(({ current_password, new_password }) =>
        change.send({ data: { current_password, new_password } }),
      )}
    >
      {change.problem && <Banner variant="error">{change.problem.message}</Banner>}
      <PasswordField
        label="Current password"
        autoComplete="current-password"
        error={errors.current_password?.message}
        {...form.register('current_password')}
      />
      <NewPasswordField
        label="New password"
        typed={typed}
        error={errors.new_password?.message}
        {...form.register('new_password')}
      />
      <PasswordField
        label="Confirm new password"
        autoComplete="new-password"
        error={errors.confirmation?.message}
        {...form.register('confirmation')}
      />
      <div className="flex flex-wrap justify-end gap-3">
        <Button variant="secondary" onClick={onClose}>
          Cancel
        </Button>
        <Button type="submit" loading={change.isPending}>
          Update password
        </Button>
      </div>
    </form>
  );
}
