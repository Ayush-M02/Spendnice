# Design system — Spendnice Sage

Visual source of truth:
- Sage design system: https://claude.ai/artifact/QwDnt1Ac273jkYYWGBPMLY
- **Final design** (both screens, auth pages, Settings and Profile; all states, light and dark): https://claude.ai/artifact/U5sgRNp9fu2mP5Sn6cy3YR. Use its "Jump to state" menu to see empty, error and alert states.

The final design decides layout. This file decides tokens and rules, and `PRODUCT_SPEC.md` and `SECURITY.md` decide behaviour. Where the design differs, follow the docs: its Change password dialog asks for 8 characters (we need 12), and its `ink-3` is slightly lighter than ours.

**Feel:** calm, friendly and reassuring. Mint ground, white cards with no borders, pill shapes, pastel category colours. Money should feel less stressful.

## 1. Tokens (`apps/web/src/styles/tokens.css`)

Define tokens as CSS variables for light and dark, and map them into Tailwind v4 with `@theme inline` so classes like `bg-surface text-ink` work. Components use token names only, never hex values.

```css
:root { color-scheme: light dark; --sn-ink: light-dark(#1c2a26, #e4efea); /* … */ }
[data-theme="light"] { color-scheme: light; }
[data-theme="dark"]  { color-scheme: dark; }
```

`light-dark()` keeps both values of a token on one line. With no `data-theme`, the system decides.

| Token | Light | Dark | Use |
|---|---|---|---|
| `bg` | #e2efe9 | #0c1513 | Page background |
| `surface` | #ffffff | #13201c | Cards, dialogs, sidebar |
| `surface-2` | #f3f8f6 | #172622 | Table headers, input wells |
| `hover` | #e8f2ee | #1d2f2a | Hover rows, meter tracks |
| `line` | #dbe7e2 | #22342f | Hairlines |
| `line-2` | #c3d5ce | #2f4640 | Input borders |
| `ink` | #1c2a26 | #e4efea | Primary text, headline numbers |
| `ink-2` | #4c5f59 | #a7bab3 | Secondary text |
| `ink-3` | #53655f | #8aa098 | Captions (on `surface`, not on `bg`) |
| `brand` | #2f7a6a | #7cc8b4 | Primary buttons, active nav, links, focus ring |
| `brand-hover` | #25665a | #9ad8c7 | Hover/pressed brand |
| `brand-weak` | #dcefe8 | #18332c | Active nav ground, selected chips, info banners |
| `on-brand` | #ffffff | #0b1a16 | Text on brand |
| `accent` | #e9785a | #f29a7c | Decorative highlights only; never text < 24px in light mode |
| `income` / `income-weak` | #237a4b / #ddf1e4 | #5fd39a / #133022 | Income, always with + or up arrow |
| `expense` / `expense-weak` | #c8452f / #fbe5df | #f08a74 / #3a1d17 | Expense, over budget, always with − or arrow |
| `warning` / `warning-weak` | #a65f00 / #fcefd9 | #f0b35e / #36290f | Near limit, always with an icon |
| `transfer` / `transfer-weak` | #5d6f80 / #e9eff2 | #9fb0bd / #1e2a2f | Transfers |
| `plan` | #cfe0da | #2c3f3a | Planned budget bars |

**Category colours** (fixed order, never change with rank; an 11th category folds into Others):

| Token | Category | Light | Dark |
|---|---|---|---|
| `cat-rent` | Rent & Housing | #8fc2b3 | #7fb8a8 |
| `cat-food` | Food & Dining | #f5bd5e | #e8b155 |
| `cat-groc` | Groceries | #b9cfae | #a6bf9a |
| `cat-shop` | Shopping | #ef8f7a | #e88470 |
| `cat-trans` | Transportation | #8db3d9 | #7fa6cf |
| `cat-util` | Utilities | #b4a6d8 | #a597cc |
| `cat-ent` | Entertainment | #ec7350 | #e46c4b |
| `cat-health` | Healthcare | #e59ab3 | #d88ca6 |
| `cat-edu` | Education | #d7b98e | #c9ab80 |
| `cat-oth` | Others | #b8bfbc | #7f8a86 |

Category icons are white line icons inside a filled `cat-*` circle (dark icons on the dark theme where contrast needs it).

**Shape, space, shadow**

| Token | Value | Use |
|---|---|---|
| `radius-sm` | 10px | Small badges, table inputs |
| `radius-md` | 14px | Menus, inset panels, table wrappers |
| `radius-lg` | 20px | Cards, dialogs |
| `radius-pill` | 999px | Buttons, text fields, tabs, chips, segmented controls, progress bars |
| `space-1…8` | 4, 8, 12, 16, 20, 24, 32px | 4-point scale. Card padding `space-5`; desktop grid gap `space-6`; phone gap `space-4`; between sections `space-8` |
| `shadow-card` | light `0 8px 24px -14px rgba(30,80,66,.28)`; dark: hairline `line` border instead | Resting cards |
| `shadow-pop` | light `0 18px 40px -12px rgba(30,80,66,.30)`; dark `0 18px 40px -12px rgba(0,0,0,.6)` | Menus, dialogs, toasts |

## 2. Typography

DM Sans for everything (self-host with `next/font`). Numbers use tabular figures (`font-variant-numeric: tabular-nums`).

| Style | Size / line | Weight | Use |
|---|---|---|---|
| `figure-xl` | 44 / 48, −0.02em | 700 | One hero number per screen (Available balance) |
| `figure` | 26 / 32, −0.015em | 700 | KPI values |
| `page-title` | 28 / 34, −0.015em | 700 | One per screen |
| `section-title` | 18 / 24 | 600 | Card headings |
| `body` | 15 / 22 | 400 | Default |
| `body-strong` | 15 / 22 | 600 | Merchant names, emphasis |
| `small` | 13 / 18 | 400 | Dates, captions, helper text |
| `label` | 12 / 16, +0.01em | 600 | Badges, chips, axis labels |

## 3. Layout

- Desktop (≥ 1024px): collapsible sidebar (logo with the collapse button beside it; Wallet View, Budget on top; Settings and the account menu at the bottom; 272px open, 72px collapsed), top bar without an avatar, 12-column card grid with `space-6` gaps, content max width 1280px.
- Tablet (768–1023px): sidebar collapses to icons.
- Phone (< 768px): bottom tab bar (Wallet View, Budget, More), round **+** in the top bar, cards stack, tables become stacked label/value rows.
- Wallet View desktop: hero balance band with 3 KPIs; donut card (7 cols) beside emergency fund card (5 cols); Transactions card full width, collapsed.

## 4. Components (`apps/web/src/components/ui`)

Build each once; features compose them.

| Component | Notes |
|---|---|
| `Button` | Variants `primary` (brand), `secondary`, `ghost`, `danger`; sizes `sm`, `md`; pill; `loading` state disables and shows spinner; icon slot. `ButtonLink` is a link that looks the same |
| `Card` | `surface`, `radius-lg`, `shadow-card`, header with title + actions |
| `KpiCard` | Label, value (`figure`, or `figure-xl` for the hero), info tooltip; the delta or bar goes under it. It has no card of its own: Wallet View puts three in one band |
| `Amount` | Takes paise (from the API) + type; renders sign, colour and `formatINR`. The only way to show money |
| `Chip` / `Badge` | Variants `brand`, `income`, `expense`, `warning`, `transfer`, `neutral`; always text, optional icon |
| `TypeTag` | Income (down arrow, green), Expense (up arrow, red), Transfer (arrows, slate) |
| `CategoryTag` / `CategoryIcon` | From the `GET /categories` response (which comes from the API registry) |
| `Segmented` | Pill radio group (period filter, type, alert tone) |
| `Tabs` | Radix Tabs; selected tab has a 3px `brand` underline |
| `Dialog` | Radix Dialog; wide variant for Add transaction; focus trapped; Escape closes (asks to confirm if an upload is running). `position="bottom"` is the phone's More sheet. `ConfirmDialog` asks before something hard to undo and starts on Cancel |
| `Menu` | Radix Dropdown (Add transaction menu) |
| `Avatar` | The person's photo, or their initials without one, `sm` or `lg`; decorative, so their name always stands beside it or labels it |
| `Field` | Label, help and error around one control. `TextField` and `SelectField` use it |
| `Logo` | App icon and smiling wordmark (§8) |
| `PasswordField` | `TextField` with a show or hide button |
| `TextField`, `MoneyInput` (₹ prefix, numeric keyboard), `Select`, `DateInput`, `Toggle` | Label above, helper text, error text in `expense` with `aria-invalid` |
| `Table` | Sortable headers, stacked rows on phones (`data-label`), empty and loading rows |
| `Toast` | `success`, `error`, `warning`, `info`; optional action (Undo); bottom-centre on phones |
| `Banner` | Inline message for errors (upload), info ("Nothing has been saved yet.") |
| `EmptyState` | Icon, title, one line, primary action |
| `Skeleton` | Matches the shape of the content it replaces; still under reduced motion |
| `Meter` | Pill progress bar; colour by state. The emergency fund's segmented months meter (one segment per target month) is `MonthsMeter` in its feature |
| `InfoTip` | KPI explanations behind an info button (the design's tooltip). A Radix Popover, so it opens on tap, click or Enter |
| `Donut` (`components/charts`) | Category slices in registry order, white icons in large slices. No list beside it: the hole shows the pointed-at or focused slice's name and amount, else the total. Each slice is a focusable `aria-pressed` button named with its category, amount and share, inside a `role="group"` labelled with the total; click, tap, Enter or Space selects it |
| `BarChart` | Budget vs actual grouped bars (`plan` vs `brand`, over months in `expense`) |

## 5. Content and tone

- Plain, friendly English, sentence case. Say what happened and what to do next: "You've used 85% of December's budget."
- Buttons are verbs: "Save transaction", "Upload a statement", "Show transactions".
- Budget comments: **jokes only for overspending or running ahead of pace; cheesy praise when on track.** Never at the person's expense. Serious mode uses plain facts. Copy lives in `PRODUCT_SPEC.md` §6.4 and the API's `alerts/domain/copy.py`; the web shows the text the API returns.
- No emoji in the interface.
- Money ₹1,50,000; dates 11 Dec 2026; ranges 01 Dec – 11 Dec 2026.

## 6. Accessibility

- Text meets 4.5:1 on `surface` in both themes. In light mode `ink-3`, `brand`, `expense` and `warning` are just under 4.5:1 on the mint `bg`: put them on cards, not on the page ground.
- State is never shown by colour alone (sign, icon or text).
- All interactive elements reachable by keyboard with a visible `brand` focus ring (2px, offset 2px).
- Touch targets at least 44 × 44px on phones.
- Charts: `role="img"`, an `aria-label` summary, and the same data available in a list or table. The Wallet donut instead makes each slice a labelled button, so its data is reachable without a list (decided 22 Dec 2026).
- Respect `prefers-reduced-motion` (no animated chart transitions).

## 7. Theme

- Light, Dark, System (default). Stored in preferences and a cookie (`sn_theme`). The server reads the cookie and sets `<html data-theme>`; for System it sets nothing and CSS follows the device. So there is no flash and no inline script to exempt from the CSP (`src/lib/theme.ts`).
- When signed in, the saved preference decides and the cookie copies it: the top bar and Settings save to the account, and `ThemeSync` brings each other device in line when the app opens there. Auth pages change the cookie only.

## 8. Logo

Locked 13 Dec 2026. Full spec: `docs/design/LOGO.md`. Files: `apps/web/public/brand/`.

- **Wordmark (option D, Smiling wordmark):** DM Sans 700. "Spend" in `ink`, "nice" in `brand`, the dot of the i and the smile under "nice" in `accent`. In the app, build it as a `Logo` component in HTML and CSS with tokens, so it follows the theme.
- **App icon ("s with smile"):** white s on a `brand` tile with an `accent` smile. Used for the collapsed sidebar, favicon and home-screen icons.

| File | Use |
|---|---|
| `favicon-32.png` | Browser tab |
| `apple-touch-icon-180.png` | iPhone home screen |
| `app-icon-192.png`, `app-icon-512.png` | Web app manifest |
| `app-icon-1024.png`, `icon-square.svg` | Store listings and maskable icons (the platform rounds them) |
| `wordmark-light.png`, `wordmark-dark.png` | Emails and social previews |
| `icon.svg` | Rounded source. Its s is live DM Sans text, which a favicon cannot load, so use the PNG there |
