import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, expect, it, vi } from 'vitest';

import { BottomTabs } from './BottomTabs';
import { Providers } from './Providers';
import { Sidebar } from './Sidebar';

const path = vi.hoisted(() => ({ name: '/wallet' }));
vi.mock('next/navigation', () => ({
  usePathname: () => path.name,
  useRouter: () => ({ refresh: vi.fn(), replace: vi.fn() }),
}));
beforeEach(() => {
  path.name = '/wallet';
  vi.stubGlobal('matchMedia', () => ({
    matches: false,
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  }));
});

it('marks the open page, and remembers a collapsed sidebar', async () => {
  render(<Sidebar initiallyCollapsed={false} account={<button type="button">Account</button>} />);
  expect(screen.getByRole('link', { name: 'Wallet View' })).toHaveAttribute('aria-current', 'page');
  expect(screen.getByRole('link', { name: 'Budget' })).not.toHaveAttribute('aria-current');

  // Beside the logo, at the top.
  const collapse = screen.getByRole('button', { name: 'Collapse sidebar' });
  expect(collapse.previousElementSibling).toHaveAttribute('href', '/wallet');
  await userEvent.click(collapse);
  expect(document.cookie).toContain('sn_sidebar=collapsed');
  await userEvent.click(screen.getByRole('button', { name: 'Expand sidebar' }));
  expect(document.cookie).toContain('sn_sidebar=open');
});

it('puts the account under Settings, which Profile counts as', () => {
  path.name = '/profile';
  render(<Sidebar initiallyCollapsed={false} account={<button type="button">Account</button>} />);
  const settings = screen.getByRole('link', { name: 'Settings' });
  expect(settings).toHaveAttribute('aria-current', 'page');
  expect(settings.nextElementSibling).toHaveTextContent('Account');
  expect(screen.queryByRole('link', { name: /Profile/ })).not.toBeInTheDocument();
});

it('keeps Settings and Profile under More on phones', async () => {
  path.name = '/settings';
  render(
    <Providers>
      <BottomTabs theme="light" />
    </Providers>,
  );
  const more = screen.getByRole('button', { name: 'More' });
  expect(more).toHaveAttribute('aria-current', 'page');
  await userEvent.click(more);
  const sheet = within(screen.getByRole('dialog', { name: 'More' }));
  expect(sheet.getByRole('link', { name: 'Profile' })).toHaveAttribute('href', '/profile');
  expect(sheet.getByRole('button', { name: 'Dark theme' })).toBeVisible();
  await userEvent.keyboard('{Escape}');
  expect(more).toHaveFocus();
});
