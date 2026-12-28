'use client';

import { useState } from 'react';
import { useForm } from 'react-hook-form';

import { schemas, useExportsMyData } from '@/api';
import { Banner } from '@/components/ui/Banner';
import { Button } from '@/components/ui/Button';
import { Dialog } from '@/components/ui/Dialog';
import { PasswordField } from '@/components/ui/PasswordField';
import { formResolver } from '@/lib/api/form';
import { useFormMutation } from '@/lib/api/formMutation';
import { saveFile } from '@/lib/download';

import { NeedsPassword } from './NeedsPassword';

interface ExportDataProps {
  email: string;
  hasPassword: boolean;
}

export function ExportData({ email, hasPassword }: ExportDataProps) {
  const [isOpen, setIsOpen] = useState(false);
  const close = () => setIsOpen(false);
  return (
    <Dialog
      title="Export my data"
      open={isOpen}
      onOpenChange={setIsOpen}
      trigger={
        <Button variant="secondary" size="sm">
          Export
        </Button>
      }
    >
      {hasPassword ? (
        <ExportDataForm onClose={close} />
      ) : (
        <NeedsPassword email={email} action="export your data" onClose={close} />
      )}
    </Dialog>
  );
}

function ExportDataForm({ onClose }: { onClose: () => void }) {
  const form = useForm({
    resolver: formResolver(schemas.ExportsMyDataBody),
    defaultValues: { current_password: '' },
  });
  const exportData = useFormMutation(useExportsMyData, form, {
    successMessage: 'Your data is downloading.',
    onSuccess: (file: unknown) => {
      if (file instanceof File) saveFile(file);
      onClose();
    },
  });
  return (
    <form
      noValidate
      className="flex flex-col gap-4"
      onSubmit={form.handleSubmit((data) => exportData.send({ data }))}
    >
      <p className="text-ink-2">
        A ZIP of everything Spendnice keeps about you: your account, profile, settings,
        transactions, budgets, emergency fund and security records, with your transactions as a
        spreadsheet too. Receipts and your photo are listed but not included.
      </p>
      {exportData.problem && <Banner variant="error">{exportData.problem.message}</Banner>}
      <PasswordField
        label="Current password"
        autoComplete="current-password"
        error={form.formState.errors.current_password?.message}
        {...form.register('current_password')}
      />
      <div className="flex flex-wrap justify-end gap-3">
        <Button variant="secondary" onClick={onClose}>
          Cancel
        </Button>
        <Button type="submit" loading={exportData.isPending}>
          Download
        </Button>
      </div>
    </form>
  );
}
