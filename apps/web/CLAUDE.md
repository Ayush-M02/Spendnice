# CLAUDE.md — Spendnice Web (apps/web)

Next.js frontend. Root rules in `/CLAUDE.md` apply; these add the frontend specifics.

## Stack
Next.js 16 (App Router) · React · TypeScript strict · pnpm · Tailwind CSS v4 (Sage tokens) · Radix UI · React Hook Form · Zod (generated) · Orval-generated API client · TanStack Query (client-side mutations and polling) · d3-shape / d3-scale for charts · Vitest + Testing Library · Playwright

## Commands (from apps/web)
```bash
pnpm dev            # :3000 (open the app through Caddy on :8080)
pnpm api:generate   # Orval: ../../openapi.json -> src/api/generated
pnpm lint && pnpm typecheck
pnpm test
```

## Rules
- **No business logic here.** Never compute balances, budget states, alert text or emergency fund results; render what the API returns.
- **Never hand-write API types, fetch calls or request schemas.** Import them from `@/api` (Orval output: typed client, TanStack Query hooks, and Zod under `schemas`). Regenerate after API changes.
- **Server Components by default.** Load page data in server components with `serverApi(systemConfig)` (`src/lib/api/server.ts`), which forwards the session cookie to the API's internal URL. Add `'use client'` only for interactive leaves.
- **Mutations** use the generated TanStack Query hooks through `useApiMutation()` (`src/lib/api/mutation.ts`), which handles the error envelope, field errors, toasts and `router.refresh()`.
- **Forms:** React Hook Form + `formResolver(<generated schema>)` (`src/lib/api/form.ts`), never `zodResolver` directly: it shows the API's messages instead of Zod's. Map API `field_errors` onto fields with `applyFieldErrors()`.
- **Formatting:** only the functions in `src/lib/format.ts`. No `toFixed`, no `toLocaleString` elsewhere.
- **Styling:** Tailwind classes backed by Sage tokens; variants with `cva`. No inline styles, no hex values in components.
- **Components:** shared primitives in `src/components/ui`; feature components in `src/features/<feature>/`. Features import each other only through `index.ts`.
- **No secrets in the browser.** Only `NEXT_PUBLIC_*` values reach the client, and those must be safe to publish.
- **No `console.*`** with user data; use `reportError()` (Sentry) for unexpected client errors.
- Every page has `loading.tsx` and `error.tsx`; every list has an empty state.
