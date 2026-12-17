'use client';

import { Eye, EyeOff } from 'lucide-react';
import { useState } from 'react';

import type { TextFieldProps } from './TextField';
import { TextField } from './TextField';

interface PasswordFieldProps extends Omit<TextFieldProps, 'type' | 'endAction'> {
  /** Tells password managers whether to fill in a password or suggest one. */
  autoComplete: 'current-password' | 'new-password';
}

export function PasswordField(props: PasswordFieldProps) {
  const [isShown, setIsShown] = useState(false);
  const Icon = isShown ? EyeOff : Eye;
  return (
    <TextField
      {...props}
      type={isShown ? 'text' : 'password'}
      // Shown as text, a password must still not be sent to a spelling service.
      spellCheck={false}
      autoCapitalize="none"
      endAction={
        <button
          type="button"
          aria-label="Show password"
          aria-pressed={isShown}
          onClick={() => setIsShown(!isShown)}
          className="grid size-11 place-items-center rounded-pill text-ink-3 hover:bg-hover"
        >
          <Icon aria-hidden className="size-5" />
        </button>
      }
    />
  );
}
