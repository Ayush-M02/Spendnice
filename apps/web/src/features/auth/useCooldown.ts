'use client';

import { useEffect, useState } from 'react';

/** Count down from `seconds` after `start()`. Returns 0 when it is over. */
export function useCooldown(seconds: number): [secondsLeft: number, start: () => void] {
  const [secondsLeft, setSecondsLeft] = useState(0);
  const isRunning = secondsLeft > 0;
  useEffect(() => {
    if (!isRunning) return;
    const timer = setInterval(() => setSecondsLeft((left) => left - 1), 1000);
    return () => clearInterval(timer);
  }, [isRunning]);
  return [secondsLeft, () => setSecondsLeft(seconds)];
}
