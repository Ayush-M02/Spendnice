# Product spec

Source of truth for behaviour. Visual source of truth: the **Spendnice Sage** wireframe and design system (links in `DESIGN_SYSTEM.md`). Formulas are defined once in `DATA_MODEL.md` §4; this file describes what the user sees.

## 1. Product in one paragraph

Spendnice helps a young earner in India see where their money goes and stay within budget without stress. They add transactions by hand (uploading a bank statement comes after launch), see a clear Wallet View for any period, set an overall and per-category budget, and get alerts that joke when they overspend and cheer when they are on track. A compact emergency fund calculator tells them how many months they are covered.

**Example user:** Ananya Iyer, young professional in Bengaluru. Salary ₹60,000 on the 1st, rent ₹12,000, ₹5,000 a month to an emergency fund, ₹10,000 SIP, budget ₹40,000.

## 2. Global rules

- Currency: ₹ INR only. Indian grouping (₹1,50,000). No decimals unless the value has paise.
- Dates: `11 Dec 2026` (`DD MMM YYYY`); ranges `01 Dec – 11 Dec 2026`. Week starts Monday.
- Earliest allowed transaction date: **01 Sep 2026** (fixed). Applies to manual entry, edits, imports and the Custom period filter.
- "Today" is the user's local date (default `Asia/Kolkata`).
- Transaction types: **Income**, **Expense**, **Transfer**. Manual entry offers Income and Expense only. Transfer appears for imported rows and when editing.
- Transfers never count as expenses or towards budgets. Transfers to savings and investments (`xsave`) reduce Available balance.
- Every category has a fixed colour and icon everywhere (registry in `DATA_MODEL.md` §3).
- Semantic colour: green = income (+), red = expense (−), amber = warning (with icon). Never colour alone.
- Light, dark and system theme. Default follows the device.

## 3. Navigation and app shell

- **Desktop:** collapsible left sidebar: the logo with the collapse button beside it (collapsed, the button takes the logo's place; tablets show icons only and have no button), **Wallet View** and **Budget** at the top; **Settings** and the account (photo and name) at the bottom. The account opens a menu with only **Log out** (confirm); it does not open a page. Profile opens from Settings, and the sidebar marks Settings while it is open. Top bar: page title, **Add transaction** button (opens menu), budget alert **bell** with count, theme toggle. No avatar in the top bar.
- **Phone (< 768px):** bottom tab bar with Wallet View, Budget, More (Settings, Profile). Top bar has a round **+** button for Add transaction and the bell.
- The Budget nav item shows a badge when there are non-ok alerts and alerts are on.

## 4. Wallet View (`/wallet`)

Header: "Welcome back, {first name}" and "Showing **{period label}** · {sub label}".

### 4.1 Period filter
- Segmented control: **Monthly** (default, current month) | **Weekly** | **Custom**.
- Monthly and Weekly have previous / next arrows. Next is disabled at the current period.
- Custom shows From and To date inputs. From ≥ first transaction date; To ≤ today; From ≤ To.
- Period lives in the URL search params (`?mode=month&m=2026-12`) so it survives reload and can be shared.
- Changing period shows skeletons while loading.

### 4.2 KPIs (3 cards)
| KPI | Value | Tooltip |
|---|---|---|
| **Available balance** (hero, `figure-xl`) | Starting amount + income − expenses − moved to savings and investments | Shows the formula with the actual numbers |
| **Starting amount** | Money carried into the period: all income minus expenses minus savings transfers recorded before the period starts. Starts at ₹0 for a new user (no opening balances are asked for) | "Emergency fund and investments are tracked separately." |
| **Total expenses** | Sum of expenses in the period | "Transfers between your own accounts and card bill payments are not counted." |

Under Available balance: a thin bar split into spent / saved / available.

### 4.3 Where your money went (category donut)
- Donut of expenses by category for the period, slices in category colours with white category icons inside slices that are large enough.
- No list of categories beside the chart: a slice's category name and amount appear in the hole only while it is pointed at (or focused with the keyboard). Otherwise the hole shows total spending.
- Click, tap or Enter on a slice selects it and shows a detail panel: category name, amount, share of spend, change vs previous period, and its newest transactions in the period (date, payment method and amount). **See all N in history** opens the Transactions card below, filtered to that category.
- Legend lists categories with amounts. With no expenses in the period, the donut's place shows a grey ring with ₹0 and "No spending yet".

### 4.4 Emergency fund calculator (compact)
- Exactly **4 inputs** and the result, no explanatory text:
  - Monthly essentials (₹) — has a "Use my average" action that fills the average of essential categories over the last 3 full months
  - Target months: 3, 6, 9, 12 (default 6)
  - Current savings (₹)
  - Monthly contribution (₹)
- Result: "{coverage} of {months} months covered" with a segmented progress bar (one segment per month), and three figures: **Target**, **Still needed**, **Goal reached** (month name, "Reached", or "—").
- Status chip: **Fully covered** (coverage ≥ target months, green), **Building well** (≥ 3 months, brand), **Below 3 months** (warning).
- Inputs save automatically per user: 600 ms after typing stops, or at once when a field is left, so moving to another period or page keeps what was typed. A save that fails says **Not saved** and is tried again on the next change or when a field is left.

### 4.5 Transactions card
- Collapsed by default with a **Show transactions** button. Expanded: filters (type, category, payment method, source, date range within the period), sort by date or amount, 10 rows per page. Transactions have no description, so there is no search.
- Columns: Date, Category (icon + name), Type (tag), Amount (signed, coloured), Source (Manual / Bank upload), Actions (the receipt, when there is one; edit; delete). A row's buttons are named by its category, amount and date: "Edit Food & Dining, ₹450, 11 Dec 2026".
- Delete asks for confirmation, then shows a toast with **Undo** (restores the soft-deleted row).
- **Export** downloads CSV of the current filters (columns: Date, Category, Type, Payment method, Amount, Source; Account joins them when accounts arrive after M2). Dates as `11 Dec 2026`; amounts in rupees, negative for expenses. Excel and PDF are later.

### 4.6 Empty state (new user)
The page keeps its usual layout: the period filter on the current month, the KPIs at ₹0, the donut as a grey ring, the emergency fund card and an empty Transactions card. The subtitle says "Add your first transaction with Add transaction, and these fill in." (Before 29 Dec 2026 a "Let's build your money picture" card stood in their place.)

## 5. Add transaction

Opened from the top bar button (desktop) or + (phone). A menu offers:
- **Manual entry** — "Add one income or expense"
- **Upload file** — "Bank statement as PDF, CSV or Excel", with a **Coming soon** chip until statement import arrives

Each opens a wide dialog with two tabs (Manual entry | Upload file).

### 5.1 Manual entry
| Field | Rules | Error copy |
|---|---|---|
| Type | Expense (default) or Income, segmented | |
| Amount | Required, > ₹0, ≤ ₹1,00,00,000, max 2 decimals | "Enter an amount." / "Amount must be more than ₹0." / "That looks too large. Check the amount." |
| Category | Required, from the categories for the chosen type | "Choose a category." |
| Category name | Only for **Others** and **Other income**, optional, up to 40 characters. Shown in place of the category in the list, the toast and the CSV; budgets and the donut still count it as Others | "Use 40 characters or fewer." |
| Date | Required, default today, not in the future, not before **01 Sep 2026** (`EARLIEST_TRANSACTION_DATE` in `core/limits.py` in the API) | "Pick a date." / "Date can't be in the future." / "Date is too far back." |
| Payment method | Expenses only: UPI (default), Debit card, Credit card, Net banking, Cash. Income has none (hidden, never sent); an income edited into an expense or transfer must get one | "Choose a payment method." |
| Account | Optional, user's accounts. Hidden until accounts can be created (after M2) | |

Laid out as in the design: the type, then Amount and Category, then Category name (Others only), Payment method (expenses only) and Date, in two columns (one on phones). There is no description, and no receipt here: a receipt or bill (image or PDF, up to 5 MB) is added by editing the transaction.

Buttons, on the right: **Clear**, then **Save transaction**. On save: toast "Transaction saved · −₹450 · Food & Dining · 11 Dec 2026" with Undo, the dialog closes and Wallet View shows (keeping its period when already open). **Clear** resets the form. On validation error, focus the first invalid field.

Changing the type clears the category, since categories belong to one type. **Edit** has the same fields (with Transfer as a type) and the receipt: add, view, replace or remove it.

### 5.2 Upload file (statement import)
> **Not in the launch version (decided 28 Dec 2026).** Until it is built (M5, after launch), the menu item and the dialog's tab carry a **Coming soon** chip (the tab's is hidden on phones, where there is no room), and the tab shows "Statement upload is coming soon" and points to Manual entry. The rest of this section is the design for later.

1. **Choose file:** drag and drop or Browse. PDF, CSV, XLS or XLSX, up to 10 MB, one statement at a time. Note: "Statements are read once to extract transactions, then deleted. Password-protected PDFs need the password."
2. **Password:** if the PDF is encrypted, ask for the password (never stored).
3. **Progress:** steps shown in order: Uploading file → Reading statement → Detecting income, expenses and transfers → Categorising transactions → Checking for duplicates. **Cancel upload** asks for confirmation.
4. **Review:** banner "Nothing has been saved yet." Summary chips: new, need review, possible duplicates, transfers. Table: select checkbox, Date, Description, Amount, Type (editable), Suggested category (editable), confidence, status chip. Statuses: **New**, **Needs review** (low confidence), **Possible duplicate** (unticked by default, explained), **Own-account transfer**, **Edited**. Buttons: **Save selected (n)**, **Save all**, **Discard**.
5. **Done:** toast "{n} transactions imported · {k} transfers kept out of expenses". Run breach detection and show a breach toast if a budget was crossed.

**Upload errors** (shown as a red banner above the drop zone):
| Case | Title | Body |
|---|---|---|
| Wrong type | We can't read .{ext} files | Upload your statement as PDF, CSV, XLS or XLSX. Most banks offer these under "Download statement" in net banking. |
| Too large | File is larger than 10 MB | Download a shorter date range, or export as CSV which is much smaller. |
| Wrong/missing PDF password | This PDF is password protected | Enter the statement password. Many banks use a mix of your name and date of birth. |
| Unreadable / no rows | We couldn't find transactions in this file | Check it is a bank statement, or try CSV. |
| Too many rows | This statement has more than 5,000 rows | Upload a shorter date range. |
| Server busy / unknown | Something went wrong reading your statement | Try again in a minute. Your file was not saved. |

**Type detection rules (defaults, refined per bank adapter):** credits → Income; debits → Expense; own-account transfers (IMPS/NEFT to self, matching the user's own account numbers), credit card bill payments, ATM cash withdrawals, transfers to savings/SIP/investments → Transfer with the matching transfer category.

**Old rows:** statement rows dated before 01 Sep 2026 are skipped, and the review screen says "{n} rows before 01 Sep 2026 were skipped."

**Duplicate rule:** same user, same date, same amount, same type and normalised description (or same bank reference) as an existing transaction → Possible duplicate. Against a transaction typed in by hand (whose old text, if any, is never compared), or when either side has no description, the same date, amount and type is enough.

## 6. Budget (`/budget`)

Header: month stepper (previous / next month, cannot go past current month). Red banner, while alerts are on and any of the month's budgets is over its limit: "{names} has crossed the limit in {Month}." It names up to two ("Your overall budget and Shopping have crossed…"), then "Food & Dining, Shopping and {n} more"; under it, the first one's comment in the person's tone and **See all alerts**. A budget that is repeatedly over but under its limit this month does not count.

Budgets keep their history. Each month shows the budgets it had: a change applies from the month it is saved in, and earlier months keep theirs. So saving, editing and removing happen on the current month; an earlier month shows its budgets read-only, with a link back to this month. The overall budget counts from its **Start date**: a budget saved with a later start date (planning next month) leaves the current one in force until then, a month that ends before the first budget's start date has none, and a first budget's start date earlier than the save takes it back to that date. A category budget counts from the month it was added.

### 6.1 Overall budget tab (default)
- Form: **Amount** (₹), **Period** (Monthly | Weekly), **Start date**. Save button. It shows the latest save; a first budget's start date is the 1st of this month. Under it: "Changes apply from this month. Earlier months keep the budget they had." For a first budget: "Your budget counts from its start date, even if that is in an earlier month."
- A budget saved with a start date in a later month shows "Your new budget starts on {date}. Until then, the earlier one applies." ("Your budget starts on {date}. This month has none." when there was none.)
- "{Month} at a glance", 3 KPIs: **Budget** (the month's own, a weekly amount counted once for every 7 days), **Spent**, **Left** (or **Over** in red). No utilisation % and no meter. A month without an overall budget shows Budget "None" and Spent.
- An earlier month shows "{Month} is view-only" in place of the form, with **Go to this month**. The month lives in the address (`/budget?month=2026-11`); one the API refuses opens the current month.

### 6.2 Category-wise tab
The two tabs are **Overall** and **Category-wise**; the chosen one is in the address (`/budget?tab=category`), so stepping months keeps it.
- Shared period for all category budgets (Monthly | Weekly). It saves as soon as it changes: "Category budgets are now weekly. Each amount stays the same."
- Table: Category, Budget (**Budget / week** when weekly, with "₹{x} this month" under each amount), Spent, Left / over ("₹{x} left", or "₹{x} over" in red), Used (bar and %: red when over; amber with a warning icon when its alert says the budget is close to the limit, that is `near`, or `repeat` while still under it, and only while alerts are on), Actions (edit, remove). **No last-3-months column.**
- Footnote: "₹{allocated} allocated to categories out of your ₹{overall} overall budget for {month}." then "The remaining ₹{x} covers rent and categories without their own budget.", "Nothing is left for rent and categories without their own budget." when it is exactly used, or a warning "Category budgets add up to more than your overall budget." Without an overall budget: "₹{allocated} allocated to categories for {month}, which has no overall budget."
- **Remove** asks first: "Remove the {c} budget?" — "From this month, {c} has no budget of its own. Earlier months keep theirs."
- Empty: "No category budgets yet" with **Add category budget**. An earlier month shows its budgets without the period, Add or the actions.
- **Add category budget** dialog: category (only expense categories without a budget), amount > ₹0 ("Amount must be more than ₹0.", the same message as every amount). Under the amount: "You spent about ₹{avg} a month on {c} over {Sep–Nov}.", from the whole months before this one (up to 3, none before Sep 2026); hidden in Sep 2026, when there are none. With no spending then: "You spent nothing on {c} over {Sep–Nov}." **Edit** shows the same dialog with the category fixed.

### 6.3 Alerts and comparison section
Two tabs; **Budget alerts** is the default, **Budget vs actual** is behind the second tab. The chosen one is in the address (`/budget?view=actual`), so stepping months keeps it, as it keeps the upper tab.

**Budget alerts:** one card per budget (overall + each category), sorted repeat, over, near, pace, ok. Each card shows the state chip, the comment (humorous or serious), and the facts line: "₹{spent} of ₹{budget} · {p}% · ₹{x} left/over · over in {h} of the last {n} months" ("over last month" when only one month is compared), the last part only when it was over in any of the months compared (up to 3, none before Sep 2026). A **Funny comments** switch changes the tone at once and saves it (same setting as Settings › Alert tone). If alerts are off: empty state "Budget alerts are off" with **Turn alerts on**. A month without budgets: "{Month} has no budgets, so there is nothing to flag."

**Budget vs actual:** a legend (Planned budget, Actual spend, Over budget) beside the heading. Overall → "Budget vs actual by month": a pair of bars for each of up to 6 months ending with the one on show (budget in `plan`, actual in brand; over-budget months in `expense`), the month on show highlighted, the current month marked "*" ("* This month so far."). Pointing at, tapping or tabbing to a month shows its figures in words under the chart: "November 2026: budget ₹40,000, spent ₹45,000, 113%, ₹5,000 over", "(to date)" for the current month, "no overall budget, spent ₹x" for a month without one. Bars never navigate. Category → "Budget vs actual by category · {Month}": each category's budget bar above its spending bar on one scale, most used first, with "Plan ₹x" and "₹{s} · {p}%" (and "· ₹{x} over" in red); "Add category budgets to compare them with your spending." when there are none.

### 6.4 Alert states (engine defined in `DATA_MODEL.md` §4.4)
| State | When | Tone |
|---|---|---|
| `ok` | Under threshold and on pace | **Cheesy praise** |
| `pace` | Category spend is running > 10% ahead of the month's pace | Joke |
| `near` | Used ≥ warning threshold (70/80/90%, default 80) | Joke |
| `over` | Used > 100% | Joke |
| `repeat` | Over or near now **and** over budget in 2+ of the last 3 months | Joke |

**Jokes are only for negative states. On-track states get praise.** Never mock the user personally.

Humorous copy (pick one per alert deterministically by hashing budget id + month, so it does not change on refresh):
- near: "Your {c} budget is {p}% gone with {d} days still to go. Your wallet is asking for a little breathing space." / "Easy there. {c} has used {p}% of its budget and the month isn't over yet."
- over: "Congratulations! You have officially crossed your {c} budget, by {x}." / "Your {c} budget called. It would like a vacation. You're {x} over."
- repeat: "Your budget was a suggestion. Your {c} habits took it as a challenge." / "At this rate, your savings account might start looking for another job."
- pace: "At this pace, {c} will cross its budget around {date}. Plot twist available: spend a little less."
- ok: "{c} is at just {p}% with {r} to spare. Budget goals: crushed!" / "{c} is right on plan at {p}%. Gold star, you absolute legend!" / "{c} is at {p}% and your wallet is smiling from ear to ear." / "{c} is exactly where you planned it, with {r} left. Chef's kiss!"
- closed month that ended in `near`: "Close call! {c} finished the month at {p}% of its budget."

Serious copy:
- near: "{c} has used {p}% of its budget ({s} of {b}). {r} left for the remaining {d} days."
- over: "{c} is over budget by {x} ({s} of {b})."
- repeat: "{c} has gone over budget in {h} of the last 3 months. Consider reviewing recurring spends or adjusting this budget."
- pace: "{c} spending is ahead of pace and is projected to reach its limit around {date}."
- ok: "{c} is on track: {p}% used, {r} remaining."
- closed month that ended in `near`: "{c} closed the month at {p}% of budget ({s} of {b})."

Placeholders: `{c}` category name (or "overall"), `{p}` % used, `{s}` spent, `{b}` budget, `{r}` remaining, `{x}` over by, `{d}` days left (written "1 day" or "{d} days"), `{h}` months over, `{date}` projected crossing date (`DD MMM`).

### 6.5 Breach notification
When saving a transaction or import pushes a budget into `near` or `over` (it was not before), show a toast immediately with a link to Budget. The API sends each one's heading and text, in the person's alert tone: "Food & Dining just crossed its budget" or "Food & Dining budget at 84%" (overall: "You just crossed your overall budget", "Overall budget at 80%"), then the alert's comment, and **See budget** (which closes the Add dialog). Several at once make one toast: "{n} budgets need attention", the first one's comment and every heading. Not on delete or Undo.

**Bell and badge:** the bell shows the count of this month's non-ok alerts (screen readers hear "{n} budgets need attention"), and the Budget nav item the same count. The bell opens a list of those alerts with their comments, up to 5, and **See all on Budget**. With alerts off it says so, with a link to Settings.

**Large expense:** saving an expense of ₹5,000 or more (or editing one up to it), with Settings › Large expense alert on, also shows "Large expense: ₹12,000" — "₹12,000 on Shopping. You asked to hear about any single expense of ₹5,000 or more."

## 7. Settings (`/settings`)
- **Appearance:** Light, Dark, System default.
- **Account:** **Profile** (opens `/profile`). Change password (current, new, confirm; min 12 chars), with the date it last changed. Email preferences: Monthly money report (on), Weekly spending digest (off), Product updates (off).
- **Notifications:** Budget alerts on/off; Alert tone Humorous | Serious; Warn me at 70 / 80 / 90% used; Large expense alert for any single expense of ₹5,000 or more.
- **Region:** Currency ₹ INR; Date and number format DD MMM YYYY, 1,50,000 (read-only in v1).
- **Support:** Contact us, Help and support (FAQ), Report an issue. Hidden until there is a real support address.
- **Account actions:** Log out (confirm). Also **Export my data** and **Delete my account** (needed for DPDP compliance), both after the password, each in its own dialog; people who only use Google are asked to add one first, and the dialog offers the same link as the Password row.
  - **Export my data** downloads `spendnice-data-{date}.zip`: `spendnice-data.json` (account, sign-ins, profile, preferences, transactions, budget history, emergency fund, security events; amounts in paise) and `transactions.csv` (as the list's export). Receipts and the photo are listed, not included. It shares the CSV export's limit of 10 an hour.
  - **Delete my account** also asks to type DELETE ("Type DELETE to confirm."). Everything goes at once and every device is signed out; files follow within 24 hours. The same email can sign up again as a new account. Afterwards the page goes to sign-in with the toast "Your account has been deleted." Security records stay for their year, without the email (SECURITY.md §10).

## 8. Profile (`/profile`)
Photo (upload/remove, image ≤ 2 MB), full name, email (verified chip; changing email requires re-verification), phone (+91, optional), city, "Which best describes you?" (College student, Young working professional, Married couple, Family, Freelancer or self-employed), account created date, stats (transactions recorded, months tracked; from M2, when there are transactions to count). Edit and save; Reset discards changes.

## 9. Auth pages
Screens, as in the final design: sign in, sign up, check your email, email verified, verification link expired, forgot password, reset email sent, set a new password, reset link expired, password updated. Two columns on desktop; below 900px only the card, with the logo on top.

- **Sign up:** name, email, password (12 characters or more, with a strength hint). Links to the Terms and Privacy Policy. Always leads to "Check your email", which has **Resend email** (once a minute), **Use a different email** and **Sign in**. People can sign in and use Spendnice before verifying. Until they verify, a banner asks them to ("Verify your email so this account stays yours."): an address nobody has proved is theirs gives way to a Google sign-in with it (SECURITY.md §2). Once statement import arrives, uploading will need a verified email.
- **Sign in:** "Keep me signed in" is ticked by default. Bad credentials: "Email or password is incorrect." Too many attempts: sign-in pauses for 15 minutes and suggests a password reset.
- **Links:** verification works for 24 hours and reset for 1 hour, once each. An expired or used link offers a new one.
- **Google:** "Continue with Google" shows only when Google sign-in is set up. It appears under the sign-in and sign-up forms, follows "Keep me signed in", and creates an account on first use (no password; Settings offers to email a link to add one). If Google sends the person back, sign-in explains why: cancelled, an email Google has not verified, or anything else.

## 10. States every screen must have
Loading (skeletons), empty, error (with retry), validation errors inline, success toasts, confirmation dialogs for destructive actions (delete, cancel upload, log out, delete account).

**Live sync:** when a user is signed in on more than one device, a change saved on one (for example, a new expense) appears on the others within a few seconds, without a reload. It must not clear a form the user is filling in. If the connection drops, the app keeps working and catches up when it reconnects.

## 11. Out of scope for v1
Unit Economics / spending analytics screen, multi-currency, shared or family budgets, bank account linking via Account Aggregator, AI categorisation, native apps (a React Native app is planned after launch), Excel/PDF export, monthly email reports (setting exists, sending comes later).

## 12. Open questions
None right now.
