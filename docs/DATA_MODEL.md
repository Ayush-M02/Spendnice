# Data model and calculations

The schema lives in the SQLAlchemy models (`apps/api/src/spendnice/modules/*/models.py`) and is changed only through **Alembic** migrations. This document is the design; the code is the truth once written. Every formula in §4 has exactly one implementation, in the API domain file named next to it (under `apps/api/src/spendnice/modules/`), with unit tests.

## 1. Money and dates

| Concern | Rule |
|---|---|
| Storage | `BigInteger` column `*_paise`, always **positive**. The sign comes from the transaction type |
| In Python | `int` (type alias `Paise = int` in `core/money.py`). Never `float` |
| In the API | JSON integers in paise (`amount_paise: 45000`). Inputs from forms may also be sent as a decimal string in rupees where noted; the API parses it with `parse_inr` |
| Parsing user input | `parse_inr("1,50,000.50") → 15000050` in `core/money.py` using `Decimal`. Rejects more than 2 decimals, negatives, NaN, infinity |
| Arithmetic | Integer maths only; ratios with `Decimal` and `ROUND_HALF_UP` via `core/money.py` helpers (`percent_of`, `mul_ratio`) |
| Display (web only) | `formatINR(paise, { sign? })` in `apps/web/src/lib/format.ts` → `₹1,50,000`, `−₹450`, `+₹60,000`, `₹1,234.50` (paise shown only when non-zero), using `Intl.NumberFormat('en-IN')` |
| Limits | Single amount: > 0 and ≤ ₹1,00,00,000 (`MAX_TRANSACTION_PAISE` in `core/limits.py`) |
| Transaction dates | Postgres `date` (no time, no time zone). Must be ≥ 2026-09-01 (`EARLIEST_TRANSACTION_DATE` in `core/limits.py`) and ≤ the user's today; also a DB check constraint `date >= '2026-09-01'` |
| Timestamps | `timestamptz`, stored UTC |
| Today | `today_for(user)` in `core/dates.py`, using the user's `timezone` (default `Asia/Kolkata`, `zoneinfo`) |
| Display (web only) | `formatDate('2026-12-11') → "11 Dec 2026"`, `formatDateShort → "11 Dec"`, `formatRange → "01 Dec – 11 Dec 2026"`. The API sends ISO dates; alert copy built by the API uses the same `DD MMM` format from `core/dates.py` |

## 2. Tables

Primary keys are UUIDs (`uuid4`, generated in Python). Every user-owned table has `user_id uuid not null references users(id) on delete cascade` and an index starting with `user_id`. A shared SQLAlchemy naming convention in `db/base.py` keeps constraint names stable for Alembic.

### users (auth module)
| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| email | citext unique | lowercased |
| pending_email | citext null | A new address waiting for its confirmation link to be used. Not unique: two people may ask for one address, and only the first link used wins |
| email_verified_at | timestamptz null | |
| password_hash | text null | pwdlib argon2id; null for Google-only users |
| google_sub | text null unique | |
| password_changed_at | timestamptz | Sessions created before this are invalid |
| terms_accepted_at | timestamptz | When the person accepted the Terms and Privacy Policy |
| created_at / updated_at | timestamptz | |

### sessions
`id` uuid, `user_id`, `token_hash` (SHA-256 of the opaque cookie token, unique), `created_at`, `last_seen_at`, `expires_at` (30 days, or 24 hours without "Keep me signed in"), `ip_hash`, `user_agent` (truncated). The raw token exists only in the cookie.

### sign_in_attempts
`email_hash` text PK (HMAC of the email), `failures`, `last_failed_at`, `locked_until`. Failed sign-ins for any email, with or without an account: counting on the user's row would reveal which emails have one. Failures more than a day apart do not add up, and a sign-in clears them. Purged after a day.

### auth_tokens
`id`, `user_id`, `purpose` (reset_password, change_email; verify_email is no longer issued), `token_hash`, `created_at`, `expires_at`, `used_at`. Single use. Purged 7 days after expiring.

### profiles
| Column | Type | Notes |
|---|---|---|
| user_id | uuid PK, FK | |
| full_name | varchar(80) | |
| phone | varchar(10) null | Indian mobile, digits only, `^[6-9]\d{9}$` |
| city | varchar(60) null | |
| household_type | enum null | Null until the person picks one, because sign-up does not ask. college_student, young_professional, married_couple, family, freelancer |
| photo_key | text null | Private storage key |
| timezone | text | default `Asia/Kolkata` |
| created_at / updated_at | timestamptz | |

### preferences
| Column | Type | Default |
|---|---|---|
| user_id | PK, FK | |
| theme | enum light, dark, system | system |
| alerts_enabled | boolean | true |
| humour_enabled | boolean | true |
| warn_threshold_pct | smallint, check in (70, 80, 90) | 80 |
| large_expense_alert | boolean | true |
| large_expense_paise | bigint | 500000 (₹5,000). Read-only in the API for now |
| email_monthly / email_weekly / email_product | boolean | true / false / false |

### categories (system data, filled from the registry by its migration)
| Column | Type |
|---|---|
| id | text PK (e.g. `food`) |
| type | enum income, expense, transfer |
| name | text |
| color_token | text (e.g. `cat-food`), null for income/transfer |
| icon | text (icon name) |
| is_essential | boolean |
| sort_order | smallint |

### accounts (after M2)
| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| user_id | FK | |
| name | varchar(60) | "HDFC Savings" |
| kind | enum savings, current, credit_card, cash, wallet | |
| last4 | char(4) null | Never store full account or card numbers |
| archived_at | timestamptz null | |

### transactions
| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| user_id | FK | |
| date | date | |
| description | varchar(140) null | The bank's text, from a statement import (M5), for duplicate checks. Never shown; null for a transaction typed in by hand. Rows from before 24 Dec 2026 keep the text they had |
| description_norm | varchar(140) null | `normalise_description` in `transactions/domain/normalise.py`: one case (NFKC, casefold), runs of 6+ digits removed, `/` and `|` as spaces, single spaces; for dedupe |
| type | enum income, expense, transfer | |
| category_id | text | must match `type`: checked in the service, and by a foreign key on `(category_id, type)` to `categories (id, type)` |
| amount_paise | bigint, check > 0 | |
| payment_method | enum upi, debit_card, credit_card, net_banking, cash, null | Null exactly when `type` is income (check `payment_method_unless_income`). Income rows lost theirs on 29 Dec 2026 |
| other_name | varchar(40) null | What an Others or Other income transaction was for, typed by the person and shown in place of the category's name. Only for `oth` and `oinc` (check `only_others_have_names`; `NAMED_CATEGORY_IDS` in `categories/registry.py`) |
| account_id | uuid null FK accounts | must belong to the same user. Added with accounts, after M2 |
| source | enum manual, bank_upload | |
| import_id | uuid null FK imports | Added in M5 |
| bank_reference | varchar(64) null | UTR/ref number from the statement. Added in M5 |
| created_at / updated_at | timestamptz | |
| deleted_at | timestamptz null | Soft delete for Undo; purged after 30 days |

Indexes: `(user_id, date desc) where deleted_at is null`, `(user_id, category_id, date)`, `(user_id, type, date)`, `(user_id, date, amount_paise)` for dedupe, `(deleted_at) where deleted_at is not null` for the daily purge. Checks: `amount_paise` between 1 and `MAX_TRANSACTION_PAISE`, `date >= '2026-09-01'`, payment method null only for income, `other_name` only for Others and Other income.

A receipt is the `attachments` row that points at its transaction (`attachments.transaction_id`).

### Budget changes
Every budget change is kept with `effective_on`, the user's date when it was saved; a second save that day replaces that day's row, so only the last save of a day is kept (raising this month's budget and then planning next month's on the same day keeps only the plan). What is set now is each table's latest row. A month uses the rows in effect at its end (§4.3), so earlier months keep the budgets they had. Category budgets do not need an overall budget.

**overall_budget_changes**: `user_id` + `effective_on` (PK), `amount_paise` (> 0, up to ₹1,00,00,000, the transaction limit), `period` (enum `budget_period`: monthly, weekly), `start_date` (not before 01 Sep 2026; may be in the future): the first day this change counts. A budget planned for later leaves the one before it in force until then.

**category_period_changes**: `user_id` + `effective_on` (PK), `period`. The period every category budget's amount is for; monthly before the first row. Changing it keeps the amounts.

**category_budget_changes**: `user_id` + `category_id` + `effective_on` (PK), `amount_paise` (null = removed that day; otherwise > 0, up to ₹1,00,00,000). Expense categories only, checked by the service. The amount is as entered, for the month's category period.

Replaced `budget_settings` and `category_budgets` on 23 Dec 2026, which kept only the current values.

### emergency_funds
`user_id` PK, `essentials_paise`, `target_months` (check in 3, 6, 9, 12; default 6), `current_savings_paise`, `monthly_contribution_paise` (amounts ≥ 0, up to ₹10,00,00,000), `updated_at`. The row is created on the first save; until then `GET /emergency-fund` returns the defaults (₹0, 6 months, ₹0, ₹0).

### imports
| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| user_id | FK | |
| status | enum queued, processing, needs_password, ready, committing, committed, cancelled, failed | |
| stage | smallint | 0–4, the progress step shown in the UI |
| file_name | varchar(120) | Sanitised display name only |
| file_kind | enum pdf, csv, xls, xlsx | From magic bytes, not the extension |
| file_size | integer | |
| storage_key | text null | Set to null once the object is deleted |
| detected_bank | text null | |
| error_code | text null | |
| row_count | integer | |
| created_at / updated_at | timestamptz | |

### import_rows
`id`, `import_id` (FK, cascade), `user_id`, `row_index`, `date`, `description_raw`, `description_clean`, `amount_paise`, `direction` (credit, debit), `type`, `category_id`, `confidence` (0–100), `status` (new, review, dup, xfer, edited), `duplicate_of` (uuid null), `selected` boolean, `bank_reference`. **Purged 7 days after the import is committed, cancelled or failed.**

### attachments
`id`, `user_id`, `transaction_id` (unique: one receipt per transaction; cascades), `storage_key` (unique, `attachments/{user_id}/{uuid}`), `mime_type` (from the file's bytes), `size_bytes`, `sha256`, `created_at`. Replacing or removing a receipt deletes the old file after the commit; the purge of a transaction deleted 30 days ago deletes its file too.

### audit_events
`id`, `user_id` null, `event` (e.g. `auth.sign_in`, `auth.password_changed`, `data.exported`, `account.deleted`, `import.committed`), `ip_hash` (HMAC of IP), `user_agent` (truncated), `metadata` jsonb (ids and counts only, no PII), `created_at`. Append-only: a trigger refuses updates. `user_id` has no foreign key, so events outlive a deleted account. Retained 1 year.

### rate_limits
`key` text, `window_start` timestamptz, `count` integer, PK `(key, window_start)`.

### procrastinate_* (job queue)
Created by Procrastinate's own schema migration, applied through an Alembic migration that runs its SQL. Finished jobs are deleted (the PDF password lives only in a job's encrypted arguments).

## 3. Category registry (`modules/categories/registry.py`)

The only list of categories. The migration that fills the `categories` table holds a copy, and a test keeps the two equal, so a change here needs a migration too. The parsers, the exports and `GET /api/v1/categories` (which the web uses for forms, colours and icons) all read it.

| id | Name | Type | Colour token | Essential |
|---|---|---|---|---|
| rent | Rent & Housing | expense | cat-rent | yes |
| food | Food & Dining | expense | cat-food | no |
| groc | Groceries | expense | cat-groc | yes |
| shop | Shopping | expense | cat-shop | no |
| trans | Transportation | expense | cat-trans | yes |
| util | Utilities | expense | cat-util | yes |
| ent | Entertainment | expense | cat-ent | no |
| health | Healthcare | expense | cat-health | yes |
| edu | Education | expense | cat-edu | yes |
| oth | Others | expense | cat-oth | no |
| salary | Salary | income | | |
| freelance | Freelance | income | | |
| interest | Interest | income | | |
| refund | Refund | income | | |
| oinc | Other income | income | | |
| xsave | To savings & investments | transfer | | |
| xcard | Card bill payment | transfer | | |
| xcash | Cash withdrawal | transfer | | |
| xself | Between own accounts | transfer | | |

Expense category order above is fixed for colours and legends. A category's colour never changes with its rank.

## 4. Calculations (one implementation each)

Notation: `Σ` over the user's non-deleted transactions. `inc`, `exp` = sums of income and expense; `sav` = sum of transfers with category `xsave`.

### 4.1 Periods — `wallet/domain/period.py`
- `month`: first day to last day of the month, `to` capped at today.
- `week`: Monday to Sunday, `to` capped at today.
- `custom`: `from`–`to` as chosen.
- No period may lie wholly before 01 Sep 2026 or start after today. `custom` is refused if `from` is before 01 Sep 2026 or `to` is after today; its From input also starts at the first transaction date, which the API returns.
- Previous period, comparing like with like:
  - `month`: the previous calendar month. While the month is not over, only the same days of it: 01–11 Dec with 01–11 Nov (up to its last day if it is shorter).
  - `week`: the week before. While the week is not over, only the same weekdays.
  - `custom`: as many days, ending the day before `from`.

### 4.2 Wallet KPIs — `wallet/domain/kpis.py`
```
startingAmount     = inc(< from) − exp(< from) − sav(< from)   // no opening balances (decided 13 Dec 2026)
totalExpenses      = exp(from..to)
availableBalance   = startingAmount + inc(from..to) − exp(from..to) − sav(from..to)
spendSplit         = { spent: exp, saved: sav, available: max(0, availableBalance) }
```
Changes and shares are whole tenths of a percent, rounded half up (`125` is 12.5%): `change = (now − earlier) / |earlier|`, null when `earlier` is 0. There is no comparison at all when the first transaction is after the previous period.

Transfers other than `xsave` (own accounts, card bills, cash withdrawals) move money between the user's own pots and do not change these numbers.

### 4.3 Budget for a period — `budgets/domain/amount.py`
```
budgetForMonth(amount, period, month) =
  period = monthly → amount
  period = weekly  → round(amount × daysInMonth / 7)
budgetForWeek(amount, period) =
  period = weekly  → amount
  period = monthly → round(amount × 7 / 30.4)
elapsedFraction(month, today) = (days from month start to min(today, month end) + 1) / daysInMonth
```
`round` is half up, to the paise. Every figure is for a month, so `budgetForWeek` is not built; `elapsedFraction` is `alerts/domain/engine.py`'s `month_days` (elapsed days / days in the month).

Which budget a month uses — `budgets/domain/history.py`. `inEffect(changes, day)` = the latest change saved on or before `day`; `monthEnd` = the month's last day (not capped at today):
```
started(day)    = inEffect(changes with start_date ≤ day, day)
overall(month)  = started(monthEnd)
                  ?? (f = started(end of the first change's month); f if f.start_date ≤ monthEnd)   // a first budget's start date before its save
                  ?? none
categoryPeriod(month) = inEffect(periods, monthEnd).period ?? monthly
category(c, month)    = inEffect(changes of c, monthEnd).amount        // none before it was added, or once removed
```
A change saved during a month covers the whole month. Saves are always dated today, so they change the current month and later ones, never earlier ones.

For a month, chosen and bounded as the Wallet View's month filter (§4.1: 01 Sep 2026 to the current one, which runs to today):
```
spent      = exp(month)                       // per category, or all of them for overall
left       = budget − spent                   // negative = over by −left
usedPct    = round(spent × 100 / budget)      // whole percent, half up
isOver     = spent > budget                   // never from the rounded percent
allocated  = Σ budgetForMonth(category budgets)
remaining  = overallForMonth − allocated      // negative = category budgets add up to more
average    = round(exp(c, whole months) / n)  // to the rupee: up to 3 whole months before this one, none before Sep 2026
```
Budget vs actual shows up to 6 months ending with the chosen one, none before Sep 2026, and the chosen month's categories by `spent / budget`, highest first.

### 4.4 Alert state — `alerts/domain/engine.py`
Inputs: `budget`, `spent`, `history` (was it over in each of the previous 3 months), `thresholdPct`, `elapsedFraction`, `isOverall`. Each earlier month is judged against its own budget (§4.3); a month without one counts as not over.
```
p        = spent / budget
overCount= number of true in history
if p > 1                      → overCount ≥ 2 ? 'repeat' : 'over'
else if p × 100 ≥ threshold   → overCount ≥ 2 ? 'repeat' : 'near'
else if elapsed < 1 and spent > 0 and !isOverall
        and spent / elapsed > budget × 1.1 → 'pace'
else                          → 'ok'
closedNearMiss = elapsed ≥ 1 and state = 'near'   // uses the "Close call!" copy
projectedCross = monthStart + ceil(budget / (spent / elapsedDays)) − 1 day
copyIndex      = hash(key + monthKey) mod templates.length   // key: "overall" or the category id; monthKey "2026-12"
                 hash = 7, then for each character: (hash × 31 + code) mod 2³²   // the design's, stable across restarts
```
All comparisons are in integers: `spent × 100 ≥ threshold × budget`, pace is `spent × days × 10 > budget × 11 × elapsedDays`, and the crossing date uses an integer ceiling. `p` in the copy is `usedPct` (§4.3).

Sort order for display: repeat, over, near, pace, ok; then the overall budget, then categories in registry order. With alerts off, `GET /alerts` returns none and a count of 0.

### 4.5 Breach detection — `alerts/domain/breach.py`
Compare each current-month budget's **level** before and after the write, in the same database transaction: `over` (spent > budget), `near` (spent × 100 ≥ threshold × budget) or `under`. Report each budget whose level rose to `near` or `over`, with its state and text after the write. Levels, not states: with 2+ months over, a budget is already `repeat` at 85%, and going over would otherwise never be reported. A backdated write leaves this month's levels as they were, so it reports nothing.

- Only when budget alerts are on. Only for creating and editing a transaction (and the import commit, M5); not for delete, restore (Undo would warn again about what it undoes) or budget saves.
- Large expense: an expense of `≥ large_expense_paise` that was not one before (new, smaller, or not an expense), when the large expense alert is on, whether or not budget alerts are on. Not on restore.

### 4.6 Emergency fund — `emergency_fund/domain/calc.py`
```
target        = essentials × months
coverage      = essentials > 0 ? saved / essentials : 0        // shown to 1 decimal
stillNeeded   = max(0, target − saved)
monthsToGoal  = stillNeeded = 0 ? 0 : (monthly > 0 ? ceil(stillNeeded / monthly) : null)
goalReached   = essentials > 0 and stillNeeded = 0 ? "Reached" : monthsToGoal ? monthName(currentMonth + monthsToGoal) : "—"
status        = coverage ≥ months ? 'fully_covered' : coverage ≥ 3 ? 'building_well' : 'below_3_months'
suggestEssentials = round to nearest ₹500 of (Σ expenses in essential categories over the last 3 full months / 3)
```
Example: essentials ₹25,000, saved ₹50,000, 6 months, ₹5,000/month → target ₹1,50,000, coverage 2.0, still needed ₹1,00,000, 20 months.

The API sends coverage as whole tenths **rounded down** (`coverage_tenths`, 20 = 2.0), so the card never reads "6.0 of 6 months covered" while the chip still says Building well; the status compares the exact amounts. It sends the goal as `goal` (`reached`, `month` or `never`) with `goal_month` (the first day of that month) only for `month`; the web shows "Reached", the month, or "—". With no essentials there is nothing to cover, so a new user sees "—", not "Reached"; a month past year 9999 is `never` too. The suggestion covers the three whole calendar months before the current one; half of ₹500 rounds up.

### 4.7 Duplicate key — `imports/domain/dedupe.py`
A row is a possible duplicate if an existing non-deleted transaction (or an earlier row in the same file) has the same `bank_reference`, or the same `date`, `amount_paise`, `type` and `description_norm`. When the existing transaction was typed in by hand (`source` is `manual`), or either side has no description, the same `date`, `amount_paise` and `type` is enough.

## 5. Data lifecycle

| Data | Kept |
|---|---|
| Raw statement file | Deleted right after extraction (in `finally`); storage lifecycle deletes anything older than 24 h |
| PDF password | Never stored in a table. Encrypted in the job's arguments only; the job is deleted on completion |
| import_rows | 7 days after the import finishes |
| Soft-deleted transactions | 30 days, then purged with their receipt files |
| Audit events | 1 year |
| Account deletion | All user rows cascade-deleted and storage objects removed within 24 h; audit event kept without PII |
