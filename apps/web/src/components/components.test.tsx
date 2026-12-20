import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, expect, it, vi } from 'vitest';

import { parseTheme } from '@/lib/theme';

import { CategoryIcon } from './category/CategoryIcon';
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

it('draws expenses in their own colour, and the rest by type', () => {
  const { container } = render(
    <>
      <CategoryIcon category={{ icon: 'utensils', color_token: 'cat-food', type: 'expense' }} />
      <CategoryIcon category={{ icon: 'briefcase', color_token: null, type: 'income' }} />
      <CategoryIcon category={{ icon: 'not-drawn-yet', color_token: null, type: 'transfer' }} />
    </>,
  );
  const [food, salary, unknown] = container.querySelectorAll('span');
  expect(food).toHaveClass('bg-cat-food');
  expect(salary).toHaveClass('bg-income-weak');
  expect(unknown).toHaveClass('bg-transfer-weak');
  // An icon the web doesn't know yet still draws something.
  expect(unknown?.querySelector('svg')).not.toBeNull();
});
