import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, expect, it, vi } from 'vitest';

import { parseTheme } from '@/lib/theme';

import { ThemeToggle } from './layout/ThemeToggle';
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
  render(<ThemeToggle initialTheme="system" />);
  expect(screen.getByRole('radio', { name: 'System' })).toBeChecked();

  await userEvent.click(screen.getByRole('radio', { name: 'Dark' }));
  expect(document.documentElement.dataset.theme).toBe('dark');
  expect(document.cookie).toContain('sn_theme=dark');

  await userEvent.click(screen.getByRole('radio', { name: 'System' }));
  expect(document.documentElement.dataset.theme).toBeUndefined();
  expect(document.cookie).toContain('sn_theme=system');
});

it.each([undefined, '', 'neon'])('treats the cookie value %j as system', (value) => {
  expect(parseTheme(value)).toBe('system');
});
