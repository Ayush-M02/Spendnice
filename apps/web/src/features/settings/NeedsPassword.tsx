import { Button } from '@/components/ui/Button';

import { AddPassword } from './AddPassword';

interface NeedsPasswordProps {
  email: string;
  /** What the password is for, such as "export your data". */
  action: string;
  onClose: () => void;
}

/** People who only sign in with Google add a password before exporting or deleting. */
export function NeedsPassword({ email, action, onClose }: NeedsPasswordProps) {
  return (
    <div className="flex flex-col gap-4">
      <p className="text-ink-2">
        You sign in with Google, so add a password first: it is how we check it is you before you{' '}
        {action}. We’ll email you a link to set one.
      </p>
      <div className="flex flex-wrap justify-end gap-3">
        <Button variant="secondary" onClick={onClose}>
          Cancel
        </Button>
        <AddPassword email={email} size="md" onSent={onClose} />
      </div>
    </div>
  );
}
