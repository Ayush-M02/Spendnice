import type { NextRequest } from 'next/server';
import { NextResponse } from 'next/server';

import { contentSecurityPolicy } from '@/lib/csp';

const CSP_HEADER = 'Content-Security-Policy';

/** Give every page its own CSP nonce. M1 adds the redirect to /sign-in. */
export function proxy(request: NextRequest): NextResponse {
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
