'use client';

import { useEffect, useEffectEvent } from 'react';

import { authMe } from '@/api';
import { ApiError } from '@/lib/api/errors';
import { useLeaveApp } from '@/lib/useLeaveApp';
import { useRefreshAll } from '@/lib/useRefreshAll';

const FIRST_RETRY_MS = 1000;
const LONGEST_RETRY_MS = 60_000;
// The server says something every 30 seconds (LIVE_HEARTBEAT_SECONDS in the API), so a longer
// silence means a dead line, such as after a laptop was asleep.
const SILENCE_MS = 70_000;

/**
 * Keep the page up to date with changes made on the person's other devices, over one
 * WebSocket (ARCHITECTURE.md §6.5). It only ever says that something changed.
 */
export function useLiveSync(): void {
  const refreshAll = useRefreshAll();
  const leaveApp = useLeaveApp();
  const onChange = useEffectEvent(() => void refreshAll());
  // A refused socket gives a page no reason, so ask the API whether the session has ended.
  const checkSession = useEffectEvent(async () => {
    try {
      await authMe();
    } catch (error) {
      // Offline, or the API is down: the next try will tell.
      if (!(error instanceof ApiError)) throw error;
      if (error.code === 'UNAUTHENTICATED') leaveApp();
    }
  });

  useEffect(
    () =>
      connect(
        () => onChange(),
        () => void checkSession(),
      ),
    [],
  );
}

/** Stay connected until the returned function is called. */
function connect(onChange: () => void, onRefused: () => void): () => void {
  let socket: WebSocket | null = null;
  let retry: ReturnType<typeof setTimeout> | undefined;
  let silence: ReturnType<typeof setTimeout> | undefined;
  let failures = 0;
  // A tab nobody is looking at catches up when it is shown, in place of loading every change.
  let missedWhileHidden = false;

  const changed = () => {
    if (document.hidden) missedWhileHidden = true;
    else onChange();
  };

  const tryLater = () => {
    // Spread out, so that a restarted server does not meet everyone at once.
    const wait = Math.min(FIRST_RETRY_MS * 2 ** failures, LONGEST_RETRY_MS);
    failures += 1;
    retry = setTimeout(openIfVisible, wait * (0.5 + Math.random() / 2));
  };

  const open = () => {
    clearTimeout(retry);
    let current: WebSocket;
    try {
      current = new WebSocket(`${location.origin.replace(/^http/, 'ws')}/api/v1/live`);
    } catch {
      // Some browsers throw when a policy blocks it. The page must work without live sync.
      tryLater();
      return;
    }
    socket = current;
    let wasAccepted = false;
    const end = () => {
      if (socket !== current) return;
      socket = null;
      clearTimeout(silence);
      current.close();
      if (!wasAccepted) onRefused();
      tryLater();
    };
    const expectMore = () => {
      clearTimeout(silence);
      silence = setTimeout(end, SILENCE_MS);
    };
    expectMore();
    current.onmessage = ({ data }) => {
      wasAccepted = true;
      failures = 0;
      expectMore();
      // Also the first message of every connection, for whatever was missed before it.
      if (data === 'changed') changed();
    };
    // Browsers always follow an error with a close.
    current.onclose = end;
  };

  const openIfVisible = () => {
    if (!document.hidden && !socket) open();
  };
  const onShown = () => {
    if (document.hidden) return;
    if (missedWhileHidden) {
      missedWhileHidden = false;
      onChange();
    }
    openIfVisible();
  };

  openIfVisible();
  document.addEventListener('visibilitychange', onShown);
  window.addEventListener('online', openIfVisible);
  return () => {
    document.removeEventListener('visibilitychange', onShown);
    window.removeEventListener('online', openIfVisible);
    clearTimeout(retry);
    clearTimeout(silence);
    const current = socket;
    socket = null;
    current?.close();
  };
}
