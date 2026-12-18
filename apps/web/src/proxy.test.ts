// @vitest-environment node
import { NextRequest } from 'next/server';
import { expect, it } from 'vitest';

import { proxy } from './proxy';

const visit = (path: string, headers = {}) =>
  proxy(new NextRequest(`http://localhost:8080${path}`, { headers }));
const policyFor = (response: Response) => response.headers.get('content-security-policy');

it('gives each request a fresh nonce and passes it to Next.js', () => {
  const [first, second] = [visit('/sign-in'), visit('/sign-in')];
  expect(policyFor(first)).toMatch(/'nonce-[A-Za-z0-9+/=]{20,}'/);
  expect(policyFor(first)).not.toBe(policyFor(second));
  expect(first.headers.get('x-middleware-request-content-security-policy')).toBe(policyFor(first));
});

it.each(['/', '/wallet', '/settings', '/not-a-page', '/sign-in/more'])(
  'sends a visitor without a session from %s to sign in',
  (path) => {
    expect(visit(path).headers.get('location')).toBe('http://localhost:8080/sign-in');
  },
);

it.each([
  '/sign-in',
  '/sign-up',
  '/forgot-password',
  '/reset-password',
  '/verify-email',
  '/confirm-email',
  '/terms',
])('lets anyone open %s', (path) => {
  expect(visit(path).headers.get('location')).toBeNull();
});

it('lets a session cookie through, for the API to check', () => {
  const response = visit('/wallet', { cookie: '__Host-sn_session=anything' });
  expect(response.headers.get('location')).toBeNull();
  expect(policyFor(response)).toBeTruthy();
});
