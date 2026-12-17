'use client';

import { useEffect, useState } from 'react';

/**
 * The secret from an emailed link, which follows a # so that servers never see it.
 * `undefined` until the browser has looked, and `null` if the link has none.
 */
export function useLinkToken(): string | null | undefined {
  const [token, setToken] = useState<string | null>();
  useEffect(() => {
    function read() {
      const found = new URLSearchParams(window.location.hash.slice(1)).get('token');
      // Out of the address bar, so it is not left in history, screenshots or shared links.
      if (found) window.history.replaceState(null, '', window.location.pathname);
      // By a second read the address is clean, so keep what the first one found.
      setToken((current) => found ?? current ?? null);
    }
    read();
    // Pasting another link into the same tab changes only the hash, without a reload.
    window.addEventListener('hashchange', read);
    return () => window.removeEventListener('hashchange', read);
  }, []);
  return token;
}
