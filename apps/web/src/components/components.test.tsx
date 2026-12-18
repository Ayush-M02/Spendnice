import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, expect, it, vi } from 'vitest';

import { parseTheme } from '@/lib/theme';

import { ThemeButton } from './layout/ThemeButton';
import { ThemeSync } from './layout/ThemeSync';
import { Button } from './ui/Button';
import { Card } from './ui/Card';

afterEach(() => {
  delete document.documentElement.dataset.theme;
});

it('disables a loading button and keeps its name', async () => {
  const onClick = vi.fn();
  render(
    <Button loading onClick={onClick}>
      Save
    </Button>,
  );
  const button = screen.getByRole('button', { name: 'Save' });
  await userEvent.click(button);
  expect(button).toBeDisabled();
  expect(button).toHaveAttribute('aria-busy', 'true');
  expect(onClick).not.toHaveBeenCalled();
});

it('names a card by its title', () => {
  render(<Card title="Budget">content</Card>);
  expect(screen.getByRole('region', { name: 'Budget' })).toHaveTextContent('content');
});

it('applies and remembers the chosen theme', async () => {
  vi.stubGlobal('matchMedia', () => ({
    matches: false,
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  }));
  render(<ThemeButton initialTheme="system" />);
  await userEvent.click(screen.getByRole('button', { name: 'Switch to dark theme' }));
  expect(document.documentElement.dataset.theme).toBe('dark');
  expect(document.cookie).toContain('sn_theme=dark');
  expect(screen.getByRole('button', { name: 'Switch to light theme' })).toBeVisible();
});

it('takes on the theme that was saved from another device', () => {
  document.documentElement.dataset.theme = 'dark';
  render(<ThemeSync savedTheme="system" />);
  expect(document.documentElement.dataset.theme).toBeUndefined();
  expect(document.cookie).toContain('sn_theme=system');
});

it.each([undefined, '', 'neon'])('treats the cookie value %j as system', (value) => {
  expect(parseTheme(value)).toBe('system');
});
