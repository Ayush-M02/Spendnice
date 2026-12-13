import { expect, it, vi } from 'vitest';

import { exitOnInvalidEnv, loadEnv } from './env';

it('names what is wrong without printing the value', () => {
  vi.stubEnv('API_INTERNAL_URL', 'not-a-url');
  vi.stubEnv('NEXT_PUBLIC_APP_ORIGIN', undefined);
  expect(loadEnv).toThrow(
    'Missing or invalid environment variables: API_INTERNAL_URL, NEXT_PUBLIC_APP_ORIGIN',
  );
});

it('returns only the variables it knows', () => {
  vi.stubEnv('API_INTERNAL_URL', 'http://api:8000');
  vi.stubEnv('NEXT_PUBLIC_APP_ORIGIN', 'http://localhost:8080');
  expect(loadEnv()).toEqual({
    API_INTERNAL_URL: 'http://api:8000',
    NEXT_PUBLIC_APP_ORIGIN: 'http://localhost:8080',
  });
});

it('stops a misconfigured server', () => {
  vi.stubEnv('API_INTERNAL_URL', undefined);
  vi.spyOn(process.stderr, 'write').mockReturnValue(true);
  const exit = vi.spyOn(process, 'exit').mockReturnValue(undefined as never);
  exitOnInvalidEnv();
  expect(exit).toHaveBeenCalledWith(1);
});
