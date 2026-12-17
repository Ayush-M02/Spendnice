import { schemas } from '@/api';

export type Strength = 0 | 1 | 2 | 3 | 4;

const LONG_CHARS = 16;
const CHARACTER_KINDS = [/[A-Z]/, /[a-z]/, /\d/, /[^A-Za-z0-9]/];
const OBVIOUS_START = /^(password|qwerty|123456|spendnice)/i;

interface PasswordHint {
  /** Bars to fill, out of 4. */
  strength: Strength;
  text: string;
}

/** A nudge while typing, never a reason to refuse. The API decides which passwords it takes. */
export function passwordHint(password: string): PasswordHint {
  const min = schemas.authSignUpBodyPasswordMin;
  if (password === '') {
    return {
      strength: 0,
      text: `At least ${min} characters. A short sentence you’ll remember works well.`,
    };
  }
  if (password.length < min) {
    return { strength: 1, text: `Too short. Use at least ${min} characters.` };
  }
  if (OBVIOUS_START.test(password)) {
    return { strength: 1, text: 'Easy to guess. Try a short sentence.' };
  }
  const isLong = password.length >= LONG_CHARS;
  const isMixed = CHARACTER_KINDS.filter((kind) => kind.test(password)).length >= 3;
  if (isLong && isMixed) return { strength: 4, text: 'Strong. Nice one.' };
  const more = 'Longer is stronger. Add a few more words.';
  return isLong || isMixed
    ? { strength: 3, text: `Good. ${more}` }
    : { strength: 2, text: `Okay. ${more}` };
}
