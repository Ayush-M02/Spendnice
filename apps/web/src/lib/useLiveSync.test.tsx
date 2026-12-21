import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render } from '@testing-library/react';
import { afterEach, beforeEach, expect, it, vi } from 'vitest';

import { ApiError } from '@/lib/api/errors';

import { useLiveSync } from './useLiveSync';

const { refresh, replace, authMe } = vi.hoisted(() => ({
  refresh: vi.fn(),
  replace: vi.fn(),
  authMe: vi.fn(),
}));
vi.mock('next/navigation', () => {
  const router = { refresh, replace };
  return { useRouter: () => router };
});
vi.mock('@/api', () => ({ authMe }));

class FakeSocket {
  static opened: FakeSocket[] = [];
  static get latest(): FakeSocket {
    return FakeSocket.opened.at(-1)!;
  }
  onmessage: ((event: { data: string }) => void) | null = null;
  onclose: (() => void) | null = null;
  close = vi.fn();
  constructor(readonly url: string) {
    FakeSocket.opened.push(this);
  }
  says(data: string) {
    this.onmessage?.({ data });
  }
}

function setHidden(hidden: boolean) {
  Object.defineProperty(document, 'hidden', { configurable: true, value: hidden });
  document.dispatchEvent(new Event('visibilitychange'));
}

function LiveSync() {
  useLiveSync();
  return null;
}

const start = () =>
  render(
    <QueryClientProvider client={new QueryClient()}>
      <LiveSync />
    </QueryClientProvider>,
  );

beforeEach(() => {
  vi.useFakeTimers();
  vi.stubGlobal('WebSocket', FakeSocket);
  FakeSocket.opened = [];
  refresh.mockReset();
  replace.mockReset();
  authMe.mockReset().mockResolvedValue({});
});
afterEach(() => {
  setHidden(false);
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

it('loads everything again on each change, but not for a sign of life', () => {
  start();
  expect(FakeSocket.latest.url).toBe('ws://localhost:3000/api/v1/live');
  FakeSocket.latest.says('changed');
  FakeSocket.latest.says('alive');
  expect(refresh).toHaveBeenCalledTimes(1);
  FakeSocket.latest.says('changed');
  expect(refresh).toHaveBeenCalledTimes(2);
});

it('connects again after a drop, waiting longer each time it is refused', async () => {
  start();
  FakeSocket.latest.says('changed');
  FakeSocket.latest.onclose?.();
  await vi.advanceTimersByTimeAsync(1000);
  expect(FakeSocket.opened).toHaveLength(2);
  expect(authMe).not.toHaveBeenCalled();

  FakeSocket.latest.onclose?.();
  await vi.advanceTimersByTimeAsync(900);
  expect(FakeSocket.opened).toHaveLength(2);
  await vi.advanceTimersByTimeAsync(1100);
  expect(FakeSocket.opened).toHaveLength(3);
  // Refused, but the session works: stay.
  expect(authMe).toHaveBeenCalledOnce();
  expect(replace).not.toHaveBeenCalled();
});

it.each([
  ['leaves once the session has ended', 'UNAUTHENTICATED', 1],
  ['stays while the API cannot be reached', 'INTERNAL', 0],
] as const)('%s', async (_, code, times) => {
  authMe.mockRejectedValue(
    new ApiError(401, { code, message: '', field_errors: {}, request_id: null }),
  );
  start();
  FakeSocket.latest.onclose?.();
  await vi.advanceTimersByTimeAsync(0);
  expect(replace).toHaveBeenCalledTimes(times);
});

it('replaces a line that has gone silent', async () => {
  start();
  const first = FakeSocket.latest;
  first.says('changed');
  await vi.advanceTimersByTimeAsync(60_000);
  first.says('alive');
  await vi.advanceTimersByTimeAsync(60_000);
  expect(FakeSocket.opened).toHaveLength(1);
  await vi.advanceTimersByTimeAsync(11_000);
  expect(first.close).toHaveBeenCalled();
  expect(FakeSocket.opened).toHaveLength(2);
});

it('catches up once when a hidden tab is shown', async () => {
  start();
  setHidden(true);
  FakeSocket.latest.says('changed');
  FakeSocket.latest.says('changed');
  expect(refresh).not.toHaveBeenCalled();
  FakeSocket.latest.onclose?.();
  await vi.advanceTimersByTimeAsync(5000);
  expect(FakeSocket.opened).toHaveLength(1);

  setHidden(false);
  expect(refresh).toHaveBeenCalledOnce();
  expect(FakeSocket.opened).toHaveLength(2);
});

it('leaves the page alone when the browser will not open a socket', async () => {
  vi.stubGlobal(
    'WebSocket',
    class {
      constructor() {
        throw new DOMException('blocked', 'SecurityError');
      }
    },
  );
  expect(start).not.toThrow();
  vi.stubGlobal('WebSocket', FakeSocket);
  await vi.advanceTimersByTimeAsync(1000);
  expect(FakeSocket.opened).toHaveLength(1);
});

it('closes for good when the app is left', async () => {
  const { unmount } = start();
  const socket = FakeSocket.latest;
  unmount();
  expect(socket.close).toHaveBeenCalledOnce();
  socket.onclose?.();
  await vi.advanceTimersByTimeAsync(120_000);
  expect(FakeSocket.opened).toHaveLength(1);
});
