const ONE_YEAR_SECONDS = 365 * 24 * 60 * 60;

/** Remember a display choice on this device, where the server can see it. Browser only. */
export function rememberChoice(name: string, value: string): void {
  const secure = window.location.protocol === 'https:' ? '; Secure' : '';
  document.cookie = `${name}=${value}; Path=/; Max-Age=${ONE_YEAR_SECONDS}; SameSite=Lax${secure}`;
}
