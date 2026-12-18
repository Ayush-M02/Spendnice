import type { NextRequest } from 'next/server';
import { NextResponse } from 'next/server';

import { contentSecurityPolicy } from '@/lib/csp';
import { SESSION_COOKIE } from '@/lib/session';

const CSP_HEADER = 'Content-Security-Policy';

/** Every other page needs a session. */
const PUBLIC_PATHS = new Set([
  '/sign-in',
  '/sign-up',
  '/forgot-password',
  '/reset-password',
  '/verify-email',
  '/confirm-email',
  '/terms',
  '/privacy',
]);

/**
 * Give every page its own CSP nonce, and send visitors without a session cookie to sign in.
 * Only the API can tell whether the cookie still works (docs/SECURITY.md §2).
 */
export function proxy(request: NextRequest): NextResponse {
  if (!PUBLIC_PATHS.has(request.nextUrl.pathname) && !request.cookies.has(SESSION_COOKIE)) {
    return NextResponse.redirect(new URL('/sign-in', request.nextUrl));
  }
  const nonce = btoa(crypto.randomUUID());
  const csp = contentSecurityPolicy(nonce, { isDev: process.env.NODE_ENV === 'development' });

  // Next.js reads the nonce from the request's copy of the header and adds it to its scripts.
  const requestHeaders = new Headers(request.headers);
  requestHeaders.set(CSP_HEADER, csp);
  const response = NextResponse.next({ request: { headers: requestHeaders } });
  response.headers.set(CSP_HEADER, csp);
  return response;
}

export const config = {
  matcher: ['/((?!_next/static|_next/image|brand/|favicon.ico).*)'],
};
