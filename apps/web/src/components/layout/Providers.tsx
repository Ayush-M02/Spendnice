'use client';

import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import type { ReactNode } from 'react';
import { useState } from 'react';

import { Toaster } from '@/components/ui/Toast';

export function Providers({ children }: { children: ReactNode }) {
  // In state, so one person's cached data can never be served to another by the server.
  const [queryClient] = useState(() => new QueryClient());
  return (
    <QueryClientProvider client={queryClient}>
      {children}
      <Toaster />
    </QueryClientProvider>
  );
}
