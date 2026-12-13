// @vitest-environment node
import { NextRequest } from 'next/server';
import { expect, it } from 'vitest';

import { proxy } from './proxy';

const policyFor = (response: Response) => response.headers.get('content-security-policy');

it('gives each request a fresh nonce and passes it to Next.js', () => {
  const first = proxy(new NextRequest('http://localhost:8080/'));
  const second = proxy(new NextRequest('http://localhost:8080/'));
  expect(policyFor(first)).toMatch(/'nonce-[A-Za-z0-9+/=]{20,}'/);
  expect(policyFor(first)).not.toBe(policyFor(second));
  expect(first.headers.get('x-middleware-request-content-security-policy')).toBe(policyFor(first));
});
