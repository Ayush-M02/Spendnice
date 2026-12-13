/** The Content-Security-Policy from docs/SECURITY.md §8. */
export function contentSecurityPolicy(nonce: string, { isDev }: { isDev: boolean }): string {
  // React's development build uses eval to rebuild server stack traces.
  const devScripts = isDev ? " 'unsafe-eval'" : '';
  return [
    "default-src 'self'",
    `script-src 'self' 'nonce-${nonce}' 'strict-dynamic'${devScripts}`,
    "style-src 'self' 'unsafe-inline'",
    // The storage host joins img-src with attachments (M2), and Sentry joins connect-src (M6).
    "img-src 'self' data: blob:",
    "connect-src 'self'",
    "font-src 'self'",
    "frame-ancestors 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "object-src 'none'",
  ].join('; ');
}
