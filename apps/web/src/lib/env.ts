import 'server-only';

import { z } from 'zod';

const envSchema = z.object({
  /** Where server components reach the API, without going through Caddy. */
  API_INTERNAL_URL: z.url(),
  /** The origin people see in the address bar. */
  NEXT_PUBLIC_APP_ORIGIN: z.url(),
});

export type Env = z.infer<typeof envSchema>;

/** Read and validate the server's environment. */
export function loadEnv(): Env {
  const result = envSchema.safeParse(process.env);
  if (!result.success) {
    const names = result.error.issues.map((issue) => issue.path.join('.')).join(', ');
    throw new Error(`Missing or invalid environment variables: ${names}`);
  }
  return result.data;
}

/** Stop the server if it is misconfigured. Next.js only logs startup errors and carries on. */
export function exitOnInvalidEnv(): void {
  try {
    loadEnv();
  } catch (error) {
    process.stderr.write(`${error instanceof Error ? error.message : 'Invalid environment'}\n`);
    process.exit(1);
  }
}
