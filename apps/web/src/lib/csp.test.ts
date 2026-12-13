import { expect, it } from 'vitest';

import { contentSecurityPolicy } from './csp';

it('matches docs/SECURITY.md in production', () => {
  expect(contentSecurityPolicy('abc', { isDev: false })).toBe(
    "default-src 'self'; script-src 'self' 'nonce-abc' 'strict-dynamic'; " +
      "style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; connect-src 'self'; " +
      "font-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'; " +
      "object-src 'none'",
  );
});

it('allows eval in development only', () => {
  expect(contentSecurityPolicy('abc', { isDev: true })).toContain("'unsafe-eval'");
});
