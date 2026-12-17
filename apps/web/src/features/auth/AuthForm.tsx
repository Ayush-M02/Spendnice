import type { ReactNode, SubmitEventHandler } from 'react';

import { Button } from '@/components/ui/Button';

interface AuthFormProps {
  onSubmit: SubmitEventHandler<HTMLFormElement>;
  isPending: boolean;
  submitLabel: string;
  children: ReactNode;
}

export function AuthForm({ onSubmit, isPending, submitLabel, children }: AuthFormProps) {
  return (
    // If someone submits before our script loads, the browser sends the form itself. With
    // the default method the password would land in the address bar and in logs.
    <form method="post" noValidate onSubmit={onSubmit} className="flex flex-col gap-4">
      {children}
      <Button type="submit" loading={isPending} className="min-h-12">
        {submitLabel}
      </Button>
    </form>
  );
}
