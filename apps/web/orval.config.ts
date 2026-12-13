import { defineConfig } from 'orval';

const input = '../../openapi.json';

export default defineConfig({
  client: {
    input,
    output: {
      target: 'src/api/generated/client.ts',
      client: 'react-query',
      httpClient: 'fetch',
      clean: true,
      override: {
        mutator: { path: 'src/lib/api/fetcher.ts', name: 'apiFetch' },
        fetch: { includeHttpResponseReturnType: false },
      },
    },
  },
  zod: {
    input,
    output: {
      target: 'src/api/generated/zod.ts',
      client: 'zod',
      override: { zod: { version: 4 } },
    },
  },
});
