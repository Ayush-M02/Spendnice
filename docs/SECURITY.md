# Security

Spendnice holds bank statements and spending history: treat every byte as sensitive personal and financial data. These rules are mandatory. A pull request that breaks one is not done.

## 1. Principles

1. **Deny by default.** Every API route needs a session unless it is on the short public list (sign-up, sign-in, sign-out, forgot/reset password, confirming a changed email, Google sign-in's start and callback, health, config). Routers get `CurrentUser` as a router-level dependency.
2. **Never trust the client.** Re-validate everything in the API: ids, types, sizes, file contents, ownership. The web's validation is only for a better experience.
3. **Least data.** Collect only what a feature needs; delete statements after extraction; never store full account or card numbers.
4. **Least privilege.** The API's DB role cannot change the schema; Alembic runs with a separate migration role. Storage credentials can only touch the Spendnice bucket, and need to list it as well as read, write and delete: deleting an account deletes everything under its folders.
5. **Defence in depth.** Pydantic validation + ownership checks + DB constraints + headers + rate limits.
6. **Fail closed.** On any doubt (unknown file type, failed check, missing session), refuse and log.

## 2. Authentication (in-house sessions, `modules/auth`)

| Topic | Rule |
|---|---|
| Method | Email + password; Google sign-in optional (OpenID Connect with `state`, `nonce` and PKCE; see the Google row). Sign-up does not verify the email address |
| Sign-up | Creates the account and a session. A taken email answers 409 `EMAIL_REGISTERED`, which tells the caller that it has an account (accepted, and limited by IP and email). Anyone can register an address they do not own: its owner takes it back with Forgot password, and sees what was entered |
| Google and existing accounts | Accept only emails Google says are verified. If the matching account never verified its email, remove its password and sessions before linking, so nobody can claim another person's email first. Link an existing account only when Google runs the mailbox (`@gmail.com`, or a Workspace `hd` claim), and likewise only create one then. Changing the password, resetting it or changing the email unlinks Google |
| Google sign-in flow | Off, and `GET /auth/google/start` a 404, until `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` are both set. Start keeps `state`, `nonce`, the PKCE verifier and "keep me signed in" in `__Host-sn_google` (10 minutes, HttpOnly, SameSite=Lax, encrypted with the app key ring) and sends the browser to Google. The callback needs that cookie and a matching `state`, deletes it, swaps the code with the verifier and client secret, and checks the ID token's signature against Google's published keys (fetched again when an unknown key id appears), issuer, audience, expiry and nonce. An account is found by Google's `sub` first, then linked by email; an email already linked to another Google account is refused. New accounts get no password and a verified email; the button says that continuing accepts the Terms. People without a password set one with an emailed reset link, and need it to change their email. Every failure redirects to `/sign-in?google_error=cancelled|unverified|failed`; nothing about the person is logged |
| Passwords | 12–128 characters. Check against breached passwords (Have I Been Pwned k-anonymity range API; fail open with a `warn` log if unreachable). Hash with **pwdlib argon2id** (`core/security.py`); rehash on login if parameters change. Never log or return them |
| Session token | 32 random bytes (`secrets.token_urlsafe(32)`) in the cookie; only its SHA-256 hash is stored in `sessions` |
| Cookie | `__Host-sn_session`, `HttpOnly`, `Secure`, `SameSite=Lax`, `Path=/`. With "Keep me signed in": idle expiry 7 days (sliding), absolute 30 days. Without it: a cookie with no `Max-Age`, so it ends with the browser, and an absolute expiry of 24 hours |
| Session fixation | New session on every sign-in; old one deleted |
| Sign out | Deletes the session row and clears the cookie. Password change deletes all other sessions and gives this one a new token |
| Brute force | Rate limit by IP and by email (§7) plus backoff per email: after 10 failures, lock for 15 minutes (`sign_in_attempts`). Same message for unknown email and wrong password: "Email or password is incorrect." Constant-time comparison; hash a dummy password when the user does not exist so timing is equal. "Too many attempts" must behave the same for unknown emails, so it does not reveal who has an account |
| Tokens (reset, change email) | Random, stored hashed, single use, expire in 24 h (change email) and 1 h (reset). Sent only by email. The worker creates the token as it sends, so a raw token is never in a job or a log. Links carry it after `#`, which browsers do not send to servers, and opening a link changes nothing until the page posts it. Forgot-password always answers "If that email exists, we've sent a link." |
| Using a link | Posting it uses it up, and cancels the user's other links of that kind. A reset cancels links of every kind, ends every session, unlinks Google, marks the email verified and lifts a sign-in lock |
| Email content | Never includes text a user typed, such as a name: anyone can enter a stranger's address, so it would let them send their own words from our domain. A password change or reset is always followed by an email saying so |
| Re-authentication | Changing email or password, exporting all data and deleting the account require the current password |
| Changing email | `POST /auth/change-email` takes the new address and the current password, saves the address as `users.pending_email` and voids earlier change-email links, so only the newest can finish. It always answers 202. The worker emails the new address a link, or, if that address already has an account, a note saying so with no link; the old address gets a notice with a way to reset the password. `POST /auth/confirm-email` uses the link, for someone signed in to that account (403 `SIGN_IN_TO_CONFIRM` otherwise), checks the address is still free (409 `EMAIL_TAKEN` otherwise), marks it verified, unlinks Google and voids every other link, which went to the old address. The page posts the link only when the person presses Confirm. The old address is captured when the change is asked for (encrypted in the job), so the notice cannot follow the account. Each new address can be asked for 3 times an hour. Sessions stay signed in. Resetting or changing the password cancels a waiting change. Addresses are never logged |
| Mobile app (after launch) | Same opaque session token, kept in the device's secure storage (Keychain/Keystore) and sent in an `Authorization` header. Design this, including how it passes the CSRF check, before the app is built |
| 2FA | Plan TOTP (pyotp) later; not in v1 |

`CurrentUser` (`modules/auth/deps.py`) is the only way to get the user in a route. It reads the cookie, looks up the hashed token, checks expiry and `password_changed_at`, refreshes `last_seen_at` at most once a minute, binds `user_id` into the log context, and raises `UnauthorizedError` otherwise.

The web's `proxy.ts` only checks that the cookie exists to redirect to `/sign-in` early; the API is the real check. Every page outside its short public list needs the cookie. `/sign-in` sends someone on to the app only after the API accepts their session, so an ended one cannot cause a redirect loop.

## 3. Authorisation (the most important rule)

- Repository functions take `user_id` and add `.where(Model.user_id == user_id)` to **every** select, update and delete.
- Never accept `user_id` from a body, query or path.
- When a request references another row (account, category budget, import, attachment, transaction), load it with `user_id`; if not found, raise `NotFoundError`. Do not reveal whether it exists for someone else.
- System categories are global and read-only.
- Every repository function has an integration test proving user B cannot read, change or delete user A's rows.

## 4. Input validation

- Every request body, query and path parameter is a Pydantic model or typed parameter. Input models use `ConfigDict(extra="forbid", str_strip_whitespace=True)`.
- Strings: `constr` max lengths from `DATA_MODEL.md`; reject control characters with a shared validator in `core/validators.py`. Unicode letters (Hindi, Tamil and others) are allowed.
- Money: `parse_inr` / positive `int` paise with the max limit. Dates: `date`, between `EARLIEST_TRANSACTION_DATE` (01 Sep 2026) and the user's today.
- Enums: Python `StrEnum` shared by the model, schema and DB enum.
- Sorting and filtering: allowlisted fields mapped to columns; page size capped at 100.
- SQL: SQLAlchemy expressions only. `text()` only with bound parameters; f-strings in SQL are banned (ruff `S608`).
- Job arguments are validated with Pydantic at the start of each task.

## 5. File uploads

Two kinds: **statements** (PDF, CSV, XLS, XLSX ≤ 10 MB) and **attachments** (JPEG, PNG, WebP, HEIC, PDF ≤ 5 MB). Profile photos: JPEG, PNG, WebP ≤ 2 MB.

1. **Caddy caps request bodies** (`request_body max_size 11MB` on `/api/v1/imports`, smaller elsewhere).
2. **Auth and rate limit run before the body is read** (dependencies on the route).
3. **Stream with a byte cap.** Read the upload in chunks into a `SpooledTemporaryFile`, counting bytes; stop and raise `PAYLOAD_TOO_LARGE` (413) past the limit. Never trust `Content-Length` alone.
4. **Type by content.** `core/file_types.py` sniffs magic bytes (`filetype` + explicit checks: `%PDF-`, ZIP `PK\x03\x04` with `[Content_Types].xml` for XLSX, OLE2 `D0CF11E0` for XLS). CSV must decode as UTF-8 (BOM optional) or UTF-16 with a BOM, contain no NUL bytes and have a delimiter. A ZIP is opened, to look for a workbook, only where XLSX is allowed: Python's `zipfile` raises more than `BadZipFile` for crafted archives, and those are caught too. The extension and browser MIME type are hints only.
5. **Random storage keys** (`statements/{uuid}`, `attachments/{user_id}/{uuid}`). Never use the original file name in a key. Keep a sanitised display name (no path separators or control characters, max 120 chars).
6. **Private bucket, server-side encryption, no public URLs.** Downloads go through `GET /api/v1/attachments/{id}`: ownership check (and the transaction must not be deleted), then a 302 to a signed URL valid for 60 seconds with `Content-Disposition: attachment`, the stored MIME type and our own file name (`receipt 11 Dec 2026.jpg`). Receipts are sent as the raw request body, like profile photos, so the session, ownership and limits are checked before the file is read. They are kept as uploaded (not re-encoded, so a photo's EXIF stays), because only their owner can download them.
7. **Parse in the worker, never in the request.** Per job: 60 s wall time (`asyncio.timeout` + parse in a subprocess via `ProcessPoolExecutor` so a hung parser can be killed), 5,000 rows, 50 PDF pages, 512 MB container memory.
8. **XLSX zip bombs and XML attacks:** before openpyxl, inspect the zip with `zipfile`: reject total uncompressed size > 50 MB, any ratio > 100:1, more than 100 entries, or path traversal names. Install **defusedxml** (openpyxl uses it automatically) to block entity-expansion attacks. Open with `read_only=True, data_only=True`; never evaluate formulas or macros (`.xlsm` is not accepted).
9. **XLS:** `xlrd` (it reads only legacy `.xls`), with `on_demand=True` and the same row caps.
10. **PDF:** `pdfplumber` text and table extraction only. Never render or execute embedded content. Cap pages and characters per page.
11. **PDF password:** sent once over HTTPS to `POST /imports/{id}/password`, encrypted with AES-256-GCM (`core/crypto.py`, key from env, key id prefix for rotation) into the job's arguments, decrypted only in worker memory, never written to a table, never logged (redacted by name), and the finished job is deleted.
12. **Delete the statement** in a `finally` block once extraction finishes or fails for good (`needs_password` keeps it until the password arrives); the bucket lifecycle deletes `statements/` objects older than 24 h as a backstop.
13. **Images:** profile photos are sent as the raw request body (`PUT /profile/photo`), not a form, so the session and limits are checked before any of it is read. Pillow opens them only as JPEG, PNG or WebP, refuses images over 25 million pixels from the header alone, before decoding, shrinks them in place first (a JPEG decodes at a fraction of its size), one photo at a time per API process, then turns them upright from EXIF, crops them square, shrinks them to at most 512 px and saves a new WebP, which leaves EXIF, GPS and everything else behind. Each photo gets a new key (`profile-photos/{user_id}/{uuid}`); the old object is deleted after the commit. `GET /profile/photo` streams it to its owner only, same origin, `Cache-Control: private, no-store`.
14. **Optional:** ClamAV scan of attachments in the worker.

## 6. Output safety

- API responses are Pydantic response models: internal fields (hashes, storage keys, other users' data) can never leak.
- React escapes text. `dangerouslySetInnerHTML` is banned by ESLint. Alert copy from the API is rendered as text.
- **CSV export** (`core/csv_safe.py`): quote all fields; prefix any cell starting with `=`, `+`, `-`, `@`, tab or carriage return with `'`.
- Error responses never contain stack traces, SQL, file paths or other users' ids. FastAPI's automatic `/docs` and `/redoc` are disabled in production.

## 7. Rate limits (`core/rate_limit.py`, Postgres-backed)

| Action | Limit |
|---|---|
| Sign in | 5 per 15 min per email and network, 30 per hour per email, 20 per 15 min per IP |
| Sign up, forgot password | 3 per hour per email (forgot password: per email and network; past 3 per email, the same answer and nothing sent), 10 per hour per IP |
| Reads of the user's data | 3,000 per minute per user |
| Using an emailed link | 20 per 15 min per IP |
| Change password | 5 per 15 min per user |
| Change email | 5 per hour per user, 10 per hour per IP |
| Profile photo upload | 10 per hour per user |
| Google sign-in | 30 per 15 min per IP, for the start and the callback each |
| Statement upload | 10 per hour per user, 1 in progress at a time |
| Attachment upload | 60 per hour per user |
| Export (the list's CSV and Export my data, together) | 10 per hour per user |
| Delete my account | 5 per 15 min per user |
| Live sync connections | 60 per minute per user, and 10 open at once per user in each API process |
| Other writes | 120 per minute per user (`WriteLimit` from `modules/auth`) |

An IPv6 /64 counts as one caller. Also capped: 200 MB of receipts per user, 50,000 rows in an export (which refuses cross-site requests), 60 s to send an upload, 100 scans in a JPEG photo, and 10 s for any database statement. Sign-in attempts are limited per email and network (and 30 an hour per email), so a stranger on one network cannot lock someone out; several networks together can, until a password reset.

Exceeding a limit raises `RateLimitError` (429 with `Retry-After`) and logs `warn`. The client IP comes from Caddy's `X-Forwarded-For`, trusted only from Caddy's address (uvicorn `--forwarded-allow-ips`). Caddy takes the header only from the proxy in front of it, and passes the API that one client address: set `FRONT_PROXY_RANGES` when deploying, or every visitor shares one IP limit. Production refuses a database URL without `?ssl=verify-full`; the migration job must set `ENV`.

## 8. CSRF, CORS and headers

- Same origin through Caddy, so **no CORS** middleware (requests from other origins are not allowed).
- **CSRF:** `SameSite=Lax` cookies, plus `core/csrf.py` middleware rejecting `POST/PUT/PATCH/DELETE` whose `Origin` (or `Sec-Fetch-Site`) is not our own origin. Never change state on `GET`.
- **WebSocket** (`/api/v1/live`, from M2b): the CSRF middleware does not cover WebSocket handshakes, and browsers do not apply CORS to them. So the endpoint itself must, before accepting:
  - refuse any `Origin` that is not exactly our own;
  - authenticate the session cookie with the same lookup as `CurrentUser` (`find_session_owner`, which does not count as activity). Never put a token in the URL;
  - rate limit handshakes and cap open sockets per user (`core/limits.py`).

  While open: close the socket when its session is signed out, revoked or expired (signal on revocation, plus a periodic re-check as a backstop). An open socket does not extend the session's idle expiry. The pages it refreshes do count, as any load does, so a tab left visible on one device stays signed in while another device makes changes. Ignore the content of client messages and cap their size (1,024 characters; production uvicorn refuses to buffer more than 64 KiB). Close codes: 4401 session ended, 1012 connect again, 1009 message too big. Send only to the session's own user, with a cross-user test.
- **Headers** set in Caddy for every response: `Strict-Transport-Security: max-age=63072000; includeSubDomains; preload`, `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy: camera=(), microphone=(), geolocation=()`, `Cross-Origin-Opener-Policy: same-origin`. API responses also get `Cache-Control: private, no-store`.
- **CSP** set by Next.js `proxy.ts` with a per-request nonce: `default-src 'self'; script-src 'self' 'nonce-{n}' 'strict-dynamic'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob: {storage host}; connect-src 'self' {sentry host}; font-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'; object-src 'none'`.
- Fonts are self-hosted (`next/font`), so no third-party font requests.

## 9. Secrets and configuration

- All secrets in env vars, validated at startup (`core/config.py` with `SecretStr`, `apps/web/src/lib/env.ts`). Production secrets in the host's secret manager, never in the repo, image or logs.
- `.env*` files are git-ignored except `.env.example`. Claude Code is blocked from reading `.env` files by `.claude/settings.json`.
- Only browser-safe values use `NEXT_PUBLIC_`. Server-only web modules import `server-only`.
- Rotate `APP_ENCRYPTION_KEYS`, `AUDIT_HASH_KEY` and storage keys yearly and on suspicion of a leak; `APP_ENCRYPTION_KEYS` holds several keys with ids so old ciphertext still decrypts during rotation.

## 10. Data protection and privacy (DPDP Act 2023)

- Plain-language privacy notice and consent at sign-up. Record when each user accepted the Terms and Privacy Policy.
- **Export my data** (a ZIP of JSON and CSV; receipts and the photo are listed, not included) and **Delete my account** in Settings, both after the password. Deletion removes the rows at once; the files under `attachments/{user_id}/` and `profile-photos/{user_id}/` go in a job that retries, and a daily sweep repeats it for accounts deleted in the last two days, so files are gone within 24 h. The audit trail keeps the deleted account's security records (event, time, browser and a hash of the address, under the account's id, never the email) for their year.
- Database and storage in an India region where possible; TLS 1.2+ in transit; encryption at rest.
- No third-party analytics or ad trackers on signed-in pages. Any future analytics must not receive amounts, descriptions or emails.
- Backups encrypted, kept 30 days, restore tested quarterly.

## 11. Dependencies and supply chain

- Lockfiles committed (`uv.lock`, `pnpm-lock.yaml`); CI installs with `uv sync --locked` and `pnpm install --frozen-lockfile`.
- `pip-audit` and `pnpm audit --prod` in CI; fail on high or critical. Renovate or Dependabot weekly.
- An advisory with no fixed release may be ignored only in `ci.yml`, by its id, with a reason and an end date after which CI fails again. Now: Pillow CVE-2026-137940, until 05 Jan 2027 (decided 22 Dec 2026).
- Justify every new dependency in the PR. Prefer the libraries already chosen in `ARCHITECTURE.md`.
- Pin GitHub Actions to commit SHAs; enable secret scanning and push protection.
- Containers: slim official base images (`python:3.13-slim`, `node:lts-slim`), non-root user, read-only filesystem except `/tmp`.
- ruff's `S` (bandit) rules are on for the API.

## 12. Security logging and monitoring

Security events (sign-up, sign-in success and failure, lockouts, sign-out, password and email changes and resets, Google linking, exports, account deletion) are written to `audit_events` and logged. Rate-limit hits (429) and refused sessions (401) are logged as warnings but not written to `audit_events`: one row per refused request would let anyone grow the table, and many have no user. A row that is not the user's is a plain 404, since user-scoped lookups cannot tell it from one that does not exist. Alert on spikes in failed sign-ins and 5xx responses. See `ERROR_HANDLING_AND_LOGGING.md`.

## 13. OWASP Top 10 (2025) checklist

| Risk | Our controls |
|---|---|
| A01 Broken Access Control | `CurrentUser` on every private router, `user_id`-scoped repositories, ownership checks, cross-user tests |
| A02 Security Misconfiguration | Settings validated at boot, docs endpoints off in production, security headers, private bucket, least-privilege DB roles, no CORS |
| A03 Software Supply Chain Failures | Lockfiles, pip-audit and pnpm audit in CI, Renovate, pinned Actions, defusedxml for XML parsing |
| A04 Cryptographic Failures | TLS everywhere, argon2id passwords, hashed session and reset tokens, AES-256-GCM for short-lived secrets, `secrets` module for randomness, no custom crypto |
| A05 Injection | SQLAlchemy bound parameters, ruff S608, Pydantic validation, React escaping, CSV formula escaping |
| A06 Insecure Design | Statements deleted after use, review before save, rate limits, re-auth for sensitive actions, parsing isolated in the worker |
| A07 Authentication Failures | Breached-password check, lockout and backoff, session rotation, revocation on password change, generic errors, timing-safe checks |
| A08 Software or Data Integrity Failures | Magic-byte checks, no formula or macro evaluation, signed short-lived URLs, reviewed migrations, generated client checked in CI |
| A09 Logging and Alerting Failures | structlog JSON with request ids, audit table, alerts on auth failures and error spikes, redaction |
| A10 Mishandling of Exceptional Conditions | `AppError` hierarchy, global handlers, fail closed, `finally` cleanup of files, no bare `except` |

## 14. Security review before each release

- [ ] New tables have `user_id`, cascade delete, and user-scoped repository functions with cross-user tests
- [ ] New inputs have Pydantic models with `extra="forbid"` and limits
- [ ] No secrets, PII or financial values in logs (check captured test logs)
- [ ] New uploads follow §5
- [ ] `pip-audit` and `pnpm audit --prod` clean
- [ ] Claude Code `/security-review` run on the branch

### Launch review (29 Dec 2026, M6)

On the whole app rather than one branch: §§1–6, 8, 9 and 12 were checked, with the evidence below. §7's limits were read, not tested again (each has its own test), §10 was built and tested in M6 PR 1 (#31), §11 is CI, and §13 sums up the rest. Claude Code's `/security-review` covers one branch's changes, so it was not run for this.

- **Fixed:** a crafted ZIP sent as a receipt, or a damaged profile photo, raised an error the handlers did not expect, so the API answered 500 instead of `UNSUPPORTED_FILE`. Found by fuzzing photos (`tests/unit/profile/test_photo.py`) and crafted archives (`tests/unit/core/test_file_types.py`).
- **Fixed:** one 50-megapixel photo took 590–970 MB to process in the API process, and four at once over 2 GB. Photos are now cut to their middle square and shrunk before anything else, limited to 25 million pixels (larger ones are refused), opened only as JPEG, PNG or WebP, and processed one at a time per process. A 25-megapixel JPEG now takes about 20 MB, a PNG about 210 MB and the worst case, a WebP, about 400 MB, which Pillow decodes whole.
- **Tested for every route in the OpenAPI schema, so new ones are covered** (`tests/integration/core/test_every_route.py`): a session is required off the public list (§1), every JSON body refuses unknown fields (§4), and no write is accepted from another site (§8, a middleware before routing). The two routes outside the schema have their own tests: the Google callback (`test_google.py`) and the live WebSocket (`test_live.py`). Every route with an id already had a cross-user test (§3).
- **Hostile receipts:** SVG, HTML, GIF and crafted ZIPs are refused. A JPEG with HTML behind it and a PDF with JavaScript are accepted, as receipts are kept as uploaded, and only ever download, as an attachment with their real type. A body without a length is still cut off at the limit.
- **Running stack:** the headers in §8 are set (the CSP's `'unsafe-eval'` is development only); `/imports` is not routed; a chunked 2 MB body to an ordinary route gets 413 from Caddy; docs are off in production (`test_system.py`).
- **Dependencies:** `pnpm audit --prod` clean for web and e2e. `pip-audit` reports Pillow CVE-2026-137940, with no fixed release: it is in `ImageMath` with images from crafted TIFFs. Spendnice uses neither (`Image.open` is limited to JPEG, PNG and WebP), so uploads cannot reach it. CI ignores it until 05 Jan 2027.
- **Logs (§12):** every argument passed to a `log` call, read from the code's syntax tree, is an id, a count, a code or a reason, or is redacted by name (`redact_sensitive`). `**exc.meta` carries only `retry_after`, `detected` and `limit`.
- **Sessions (§2):** the cookie is `__Host-`, `Secure`, `HttpOnly`, `SameSite=Lax`, `Path=/`, as the tests in `tests/integration/auth/test_sessions.py` check.
- **Output (§6):** every route declares its response; the only ones without a JSON schema are the photo, the CSV and the ZIP downloads.
- **Secrets (§9):** every secret setting is a `SecretStr`, so it never prints; the web's only public variable is `NEXT_PUBLIC_APP_ORIGIN`.
- **Open, not blocking launch:** receipts are not scanned for malware (§5.14 is optional); they reach only their owner, as downloads. Staging shows the API docs, as development does.
