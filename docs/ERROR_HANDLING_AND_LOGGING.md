# Error handling and logging

One way to raise errors, one way to turn them into responses, one way to log. If you are about to write `try`, read §3 first.

## 1. Error types (API: `core/errors.py`)

```python
class ErrorCode(StrEnum):
    VALIDATION_FAILED = "VALIDATION_FAILED"
    UNAUTHENTICATED = "UNAUTHENTICATED"
    INVALID_CREDENTIALS = "INVALID_CREDENTIALS"     # 401: wrong email or password
    LINK_EXPIRED = "LINK_EXPIRED"                   # 410: emailed link unknown, used or expired
    FORBIDDEN = "FORBIDDEN"
    NOT_FOUND = "NOT_FOUND"
    CONFLICT = "CONFLICT"
    RATE_LIMITED = "RATE_LIMITED"
    PAYLOAD_TOO_LARGE = "PAYLOAD_TOO_LARGE"
    UNSUPPORTED_FILE = "UNSUPPORTED_FILE"
    IMPORT_PASSWORD_REQUIRED = "IMPORT_PASSWORD_REQUIRED"
    IMPORT_PASSWORD_WRONG = "IMPORT_PASSWORD_WRONG"
    IMPORT_NO_ROWS = "IMPORT_NO_ROWS"
    IMPORT_TOO_MANY_ROWS = "IMPORT_TOO_MANY_ROWS"
    IMPORT_IN_PROGRESS = "IMPORT_IN_PROGRESS"
    EXTERNAL_SERVICE = "EXTERNAL_SERVICE"
    INTERNAL = "INTERNAL"


class AppError(Exception):
    status_code: ClassVar[int] = 500
    code: ClassVar[ErrorCode] = ErrorCode.INTERNAL
    expose: ClassVar[bool] = False          # True: user_message is safe to show

    def __init__(
        self,
        message: str,                        # internal, for logs
        *,
        code: ErrorCode | None = None,       # override for subclasses with several codes
        user_message: str | None = None,     # defaults to USER_MESSAGES[code]
        field_errors: dict[str, str] | None = None,
        meta: dict[str, object] | None = None,   # ids and counts only, never PII
    ) -> None: ...


class ValidationError(AppError):      status_code = 422; code = ErrorCode.VALIDATION_FAILED; expose = True
class UnauthorizedError(AppError):    status_code = 401; code = ErrorCode.UNAUTHENTICATED;   expose = True
class ForbiddenError(AppError):       status_code = 403; code = ErrorCode.FORBIDDEN;         expose = True
class NotFoundError(AppError):        status_code = 404; code = ErrorCode.NOT_FOUND;         expose = True
class ConflictError(AppError):        status_code = 409; code = ErrorCode.CONFLICT;          expose = True
class RateLimitError(AppError):       status_code = 429; code = ErrorCode.RATE_LIMITED;      expose = True  # + retry_after
class PayloadTooLargeError(AppError): status_code = 413; code = ErrorCode.PAYLOAD_TOO_LARGE; expose = True
class StatementImportError(AppError):         status_code = 422; expose = True   # IMPORT_*, UNSUPPORTED_FILE
class ExternalServiceError(AppError): status_code = 502; code = ErrorCode.EXTERNAL_SERVICE
class ServiceUnavailableError(AppError): status_code = 503; code = ErrorCode.EXTERNAL_SERVICE   # /health/ready
```

User-facing text for each code lives in one dict, `USER_MESSAGES` in `core/errors.py`, and text beside form fields in `FieldMessage` next to it, matching the copy in `PRODUCT_SPEC.md`. Do not write user-facing error strings anywhere else. Always chain the cause: `raise StatementImportError(...) from exc`.

## 2. Turning errors into responses (the only place most code catches)

### Error envelope (every non-2xx API response)
```json
{ "error": { "code": "VALIDATION_FAILED", "message": "Check the highlighted fields.",
             "field_errors": { "amount": "Amount must be more than ₹0." }, "request_id": "7f3c…" } }
```
This shape is declared as a response model so Orval generates its type for the web.

### Global exception handlers (`core/error_handlers.py`, registered in `main.py`)
| Exception | Response | Log |
|---|---|---|
| `AppError` with `expose=True` | its status, code, user message, field errors | `info` (4xx) or `warn` for 401/403/429 and ownership failures |
| `AppError` with `expose=False` | 500/502 with generic "Something went wrong. Please try again." | `error` with `exc_info` |
| `RequestValidationError` (Pydantic) | 422 `VALIDATION_FAILED`, `field_errors` mapped from `loc` to field names, messages from our custom Pydantic error messages | `info` |
| `sqlalchemy.exc.IntegrityError` not translated by a service | 409 `CONFLICT` generic | `error` (a service should have translated it) |
| Any other `Exception` | 500 `INTERNAL` generic | `error` with `exc_info`, sent to Sentry |

Routes never build error responses by hand and never catch exceptions just to return a status.

### Middleware (`core/middleware.py`)
Order: request id (read `x-request-id` or create a UUID, bind to structlog contextvars, echo in response) → access log (method, path template, status, duration; one line per request) → error boundary → CSRF check → body-size guard.

The error boundary gives refusals from the middleware inside it, and unexpected crashes, the same envelope as routes. Everything goes through `response_for` in `core/error_handlers.py`.

### Background tasks (Procrastinate)
A `@task_with_context` decorator in `core/tasks.py`: validates arguments with Pydantic, binds `request_id`/`user_id`/`job_id` from the arguments into the log context, logs start, finish and duration, and catches exceptions. For an import: `AppError` with `expose=True` → mark the import `failed` (or `needs_password`) with its `error_code`, do not retry; `ExternalServiceError` → retry up to 3 times with exponential backoff (`RetryStrategy`); anything else → mark failed with `INTERNAL`, log `error`, report to Sentry.

### Web (`apps/web`)
- `src/lib/api/fetcher.ts` (Orval mutator) parses the error envelope into an `ApiError { status, code, message, fieldErrors, requestId }`. `UNAUTHENTICATED` leads to `/sign-in`, from `serverApi` on the server and `useApiMutation` in the browser. Go by the code, not the status: a wrong password at sign-in is a 401 too.
- Forms check input with the generated schemas through `formResolver()` (`src/lib/api/form.ts`), which shows the API's own `FieldMessage` text from the generated client. A new kind of field needs a line there.
- `useApiMutation()` shows `message` in an error toast unless the form handles `fieldErrors` (via `applyFieldErrors(form, error)`, which focuses the first invalid field).
- Every route segment has `error.tsx` ("Something went wrong" card with **Try again** and the request id for support), plus `global-error.tsx` and `not-found.tsx`.
- Upload errors show as a red banner in the dialog using the API's message.
- Unexpected client errors go to `reportError()` (Sentry); never `console.log` user data.

## 3. When to write try/except (API) or try/catch (web)

Only for one of these reasons:

| Reason | Example |
|---|---|
| **Translate** a library error into an `AppError` with context | `except InvalidFileException as exc: raise StatementImportError("xlsx unreadable", code=ErrorCode.IMPORT_NO_ROWS) from exc` |
| **Translate a known DB error** | `IntegrityError` when the same Google account signs in twice at once → `GoogleSignInError` (`account/service.py`). Prefer an upsert (`ON CONFLICT`) where the write can simply merge, as budgets do |
| **Recover** with a real fallback | Bank adapter fails → generic parser, log `warn` |
| **Clean up** a resource | `try: ... finally: await storage.delete(key)` for statements; temp files with `with` / `TemporaryDirectory` |
| **Isolate** one item in a batch | One bad statement row becomes `status=review`; the rest continue |
| **Best-effort side effect** that must not fail the main action | Sending an email after commit: catch `Exception`, log `error`, continue |
| **Notice that the other side left** | `WebSocketDisconnect` while sending to a live socket: closing a tab is not an error |
| **Keep a background loop going** | The live sync listener catches connection errors, logs `warn` and connects again |
| **Enforce a timeout** | `async with asyncio.timeout(60):` around parsing; `TimeoutError` → `StatementImportError` |

Do not:
- wrap code only to log and re-raise (the handler logs it);
- `except Exception: pass`, bare `except:`, or return `None` to hide a failure;
- catch inside `domain/` (pure code raises only `ValueError` for programmer errors, which tests catch);
- log the same error at two layers. **Log once, where it is handled.**
- use exceptions for normal control flow (check with `if` first when you can).

Narrow your catches to the exceptions you expect. In TypeScript, narrow `unknown` with `instanceof ApiError`.

## 4. Database transactions

- One transaction per use case, opened in the service (`async with session.begin():`). Repositories never commit.
- Do not call storage, email or HTTP inside a DB transaction. Do them after commit, or defer a task.
- **Defer tasks after commit** with `TaskQueue.defer`. Data uses asyncpg and Procrastinate uses psycopg, so a job cannot commit together with the data. A crash between the two loses the job: any flow that depends on one needs a way to notice (for imports, a periodic check for rows stuck in `queued`).
- Use `SELECT … FOR UPDATE` when two requests could race on the same row (committing an import).

## 5. Logging (API: `core/logging.py`)

**Library:** structlog, JSON to stdout in every non-local environment; coloured console renderer locally. Standard-library logging (uvicorn, SQLAlchemy) is routed through structlog so all lines share one format. `print` is banned (ruff `T20`).

**Context:** `structlog.contextvars` holds `request_id`, `user_id`, `job_id`; middleware and `CurrentUser` bind them, so every line carries them automatically.

**Usage:**
```python
log = get_logger(__name__)
log.info("transaction.created", transaction_id=str(txn.id), source=txn.source)
log.warning("import.parser_fallback", import_id=str(imp.id), bank="hdfc")
```

**Standard fields:** `timestamp` (ISO UTC), `level`, `event`, `logger`, `service` (`api` or `worker`), `env`, `version` (git SHA), `request_id`, `user_id` (internal UUID, never email), `duration_ms`, `status`, ids and counts, `exc_info` for errors.

**Levels:**
| Level | Use for |
|---|---|
| `critical` | Cannot start or continue (bad config, DB unreachable at boot) |
| `error` | Unexpected failures, 5xx, task failed after retries. Sent to Sentry |
| `warning` | Expected but notable: rate limits, failed ownership checks, lockouts, parser fallback, slow query > 500 ms |
| `info` | One access-log line per request, one line per task, business events (`transaction.created`, `import.committed`), security events |
| `debug` | Local detail only; off in production |

**Never log:** passwords, PDF passwords, session or reset tokens, cookies, `Authorization` headers, API keys, email addresses, phone numbers, transaction descriptions, merchant names, amounts, balances, account numbers, file contents, statement rows, request or response bodies.

A redaction processor (`redact_sensitive`) replaces values for keys matching `password|pdf_password|token|secret|cookie|authorization|email|phone|description|amount|balance` (case-insensitive, nested) with `"[REDACTED]"`. It is a safety net; the rule is to log ids and counts, not data. Tracebacks keep their frames but hide the messages of SQLAlchemy, asyncpg, psycopg and Pydantic errors, which quote the offending values, and Procrastinate's messages, which spell out job arguments, are replaced. SQLAlchemy `echo` stays off outside local development.

**Web:** server-side Next.js code logs only through `src/lib/logger.ts` (pino JSON, same field names and redaction list) and only operational events; no user data. Browser code does not log.

## 6. Error tracking and alerts

- Sentry in api, worker and web with `send_default_pii=False`, request bodies scrubbed, `request_id` and `user_id` as tags.
- `GET /api/v1/health` (liveness) and `/api/v1/health/ready` (DB ping) for the host's checks.
- Alerts: 5xx rate > 1% over 5 minutes; failed imports > 20% in an hour; failed sign-ins spike; oldest queued job > 10 minutes.

## 7. Testing errors

- Unit tests assert services raise the right `AppError` subclass and code.
- One test per exception handler branch, so feature tests need not repeat them.
- Integration tests for each user-visible error state in `PRODUCT_SPEC.md` (validation messages, upload errors, 401, 404 for another user's id, 429).
- A test logs an event with every forbidden key and asserts the output shows `[REDACTED]`.
