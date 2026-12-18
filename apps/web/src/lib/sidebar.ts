/** Whether the sidebar is collapsed on this device. A cookie, so the server draws it right. */
export const SIDEBAR_COOKIE = 'sn_sidebar';

export function isSidebarCollapsed(cookie: string | undefined): boolean {
  return cookie === 'collapsed';
}
