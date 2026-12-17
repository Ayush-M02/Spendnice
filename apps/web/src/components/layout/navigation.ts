import { PiggyBank, Settings, UserRound, Wallet } from 'lucide-react';

export const MAIN_PAGES = [
  { href: '/wallet', label: 'Wallet View', icon: Wallet },
  { href: '/budget', label: 'Budget', icon: PiggyBank },
] as const;

export const PERSONAL_PAGES = [
  { href: '/settings', label: 'Settings', icon: Settings },
  { href: '/profile', label: 'Profile', icon: UserRound },
] as const;

/** Whether a page, or one inside it, is open. */
export function isOpen(href: string, pathname: string): boolean {
  return pathname === href || pathname.startsWith(`${href}/`);
}
