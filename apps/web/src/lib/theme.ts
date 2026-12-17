/** The theme lives in a cookie so the server can render it, with no flash and no inline script. */

export const THEME_COOKIE = 'sn_theme';
export const THEMES = ['light', 'dark', 'system'] as const;
export type Theme = (typeof THEMES)[number];

const CHANGE_EVENT = 'sn:theme';
const DARK_QUERY = '(prefers-color-scheme: dark)';
const ONE_YEAR_SECONDS = 365 * 24 * 60 * 60;

/** Read a cookie value that a person could have edited. */
export function parseTheme(value: string | undefined): Theme {
  return THEMES.find((theme) => theme === value) ?? 'system';
}

/** The value for `<html data-theme>`. With none set, CSS follows the system. */
export function themeAttribute(theme: Theme): 'light' | 'dark' | undefined {
  return theme === 'system' ? undefined : theme;
}

/** Apply a theme now and remember it. Browser only. */
export function setTheme(theme: Theme): void {
  const attribute = themeAttribute(theme);
  if (attribute) document.documentElement.dataset.theme = attribute;
  else delete document.documentElement.dataset.theme;
  const secure = window.location.protocol === 'https:' ? '; Secure' : '';
  document.cookie = `${THEME_COOKIE}=${theme}; Path=/; Max-Age=${ONE_YEAR_SECONDS}; SameSite=Lax${secure}`;
  window.dispatchEvent(new Event(CHANGE_EVENT));
}

/** What is on screen now, with `system` worked out. Browser only. */
export function shownTheme(): 'light' | 'dark' {
  const chosen = themeAttribute(parseTheme(document.documentElement.dataset.theme));
  return chosen ?? (window.matchMedia(DARK_QUERY).matches ? 'dark' : 'light');
}

/** Call back when `shownTheme()` may have changed. Returns a function that stops it. */
export function subscribeToTheme(onChange: () => void): () => void {
  const system = window.matchMedia(DARK_QUERY);
  system.addEventListener('change', onChange);
  window.addEventListener(CHANGE_EVENT, onChange);
  return () => {
    system.removeEventListener('change', onChange);
    window.removeEventListener(CHANGE_EVENT, onChange);
  };
}
