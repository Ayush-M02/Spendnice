import { getAuthGoogleStartUrl } from '@/api';
import { ButtonAnchor } from '@/components/ui/Button';

/** Why signing in with Google came back to the sign-in page, by the API's redirect. */
export type GoogleProblem = 'cancelled' | 'unverified' | 'failed';

export const GOOGLE_PROBLEMS: Record<GoogleProblem, string> = {
  cancelled: 'You cancelled signing in with Google. Try again, or use your email and password.',
  unverified:
    'Google hasn’t verified that email address, so we can’t use it. Use your email and password instead.',
  failed: 'We couldn’t sign you in with Google. Please try again.',
};

export function isGoogleProblem(value: unknown): value is GoogleProblem {
  return typeof value === 'string' && Object.hasOwn(GOOGLE_PROBLEMS, value);
}

/** Leaves for Google, which sends the browser back to the API and then to the app. */
export function GoogleButton({ keepSignedIn }: { keepSignedIn: boolean }) {
  return (
    <>
      <div className="flex items-center gap-3 text-small text-ink-3" aria-hidden>
        <span className="h-px flex-1 bg-line" />
        or
        <span className="h-px flex-1 bg-line" />
      </div>
      <ButtonAnchor
        variant="secondary"
        className="min-h-12"
        href={getAuthGoogleStartUrl({ keep_signed_in: keepSignedIn })}
      >
        Continue with Google
      </ButtonAnchor>
    </>
  );
}
