import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import type { ReactNode } from 'react';
import { StrictMode } from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { Providers } from '@/components/layout/Providers';

import { ConfirmEmail, ForgotPassword, ResetPassword, SignIn, SignUp, VerifyEmail } from '.';
import { passwordHint } from './passwordStrength';

const router = vi.hoisted(() => ({ refresh: vi.fn(), replace: vi.fn() }));
vi.mock('next/navigation', () => ({ useRouter: () => router }));

const fetchMock = vi.fn<typeof fetch>();
beforeEach(() => {
  vi.stubGlobal('fetch', fetchMock);
  router.replace.mockReset();
});
afterEach(() => {
  fetchMock.mockReset();
  window.history.replaceState(null, '', '/');
});

const PASSWORD = ' seven quiet mangoes ';
const done = () => new Response(null, { status: 204 });
const checkEmail = () => Response.json({ next_step: 'check_email' }, { status: 202 });
const failure = (status: number, code: string, message: string, field_errors = {}) =>
  Response.json({ error: { code, message, field_errors, request_id: 'r' } }, { status });

/** As in development, where React runs effects twice. */
const show = (page: ReactNode) =>
  render(
    <StrictMode>
      <Providers>{page}</Providers>
    </StrictMode>,
  );
const type = (label: string, text: string) => userEvent.type(screen.getByLabelText(label), text);
const press = (name: string) => userEvent.click(screen.getByRole('button', { name }));
const sent = () =>
  fetchMock.mock.calls.map(([url, init]) => [url, JSON.parse(String(init?.body)) as unknown]);

describe('SignIn', () => {
  it('explains empty fields with the API’s own messages and sends nothing', async () => {
    show(<SignIn withGoogle={false} />);
    await press('Sign in');
    expect(screen.getByLabelText('Email')).toHaveAccessibleDescription(
      'Enter an email like name@example.com.',
    );
    expect(screen.getByLabelText('Password')).toHaveAccessibleDescription('Enter your password.');
    expect(screen.getByLabelText('Email')).toHaveFocus();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it('sends the password exactly as typed, then opens the app', async () => {
    fetchMock.mockResolvedValue(done());
    show(<SignIn withGoogle={false} />);
    await type('Email', 'a&b@example.com');
    await type('Password', PASSWORD);
    await userEvent.click(screen.getByRole('checkbox', { name: 'Keep me signed in' }));
    await press('Sign in');
    expect(sent()).toEqual([
      [
        '/api/v1/auth/sign-in',
        { email: 'a&b@example.com', password: PASSWORD, keep_signed_in: false },
      ],
    ]);
    expect(router.replace).toHaveBeenCalledWith('/wallet');
  });

  it('shows a wrong password in a banner, and suggests a reset once paused', async () => {
    fetchMock
      .mockResolvedValueOnce(failure(401, 'INVALID_CREDENTIALS', 'Email or password is incorrect.'))
      .mockResolvedValueOnce(failure(429, 'RATE_LIMITED', 'Too many attempts.'));
    show(<SignIn withGoogle={false} />);
    await type('Email', 'ananya@example.com');
    await type('Password', PASSWORD);
    await press('Sign in');
    expect(await screen.findByRole('alert')).toHaveTextContent('Email or password is incorrect.');
    await press('Sign in');
    expect(await screen.findByRole('link', { name: 'reset your password' })).toBeVisible();
    expect(router.replace).not.toHaveBeenCalled();
  });

  it('can show the password', async () => {
    show(<SignIn withGoogle={false} />);
    await press('Show password');
    expect(screen.getByLabelText('Password')).toHaveAttribute('type', 'text');
    expect(screen.getByRole('button', { name: 'Show password' })).toBePressed();
  });
});

describe('Continue with Google', () => {
  const googleLink = () => screen.getByRole('link', { name: 'Continue with Google' });

  it('is hidden until Google sign-in is set up', () => {
    show(<SignIn withGoogle={false} />);
    expect(screen.queryByRole('link', { name: 'Continue with Google' })).toBeNull();
  });

  it('carries the keep-me-signed-in choice to Google and back', async () => {
    show(<SignIn withGoogle />);
    expect(googleLink()).toHaveAttribute('href', '/api/v1/auth/google/start?keep_signed_in=true');
    await userEvent.click(screen.getByLabelText('Keep me signed in'));
    expect(googleLink()).toHaveAttribute('href', '/api/v1/auth/google/start?keep_signed_in=false');
  });

  it('explains why Google sent the person back', () => {
    show(<SignIn withGoogle googleProblem="unverified" />);
    expect(screen.getByText(/Google hasn’t verified that email address/)).toBeVisible();
  });

  it('says on sign-up that Google sign-in accepts the Terms too', () => {
    show(<SignUp withGoogle />);
    expect(googleLink()).toBeVisible();
    expect(screen.getByText(/Continuing with Google also means you agree/)).toBeVisible();
  });
});

describe('SignUp', () => {
  async function fillIn() {
    show(<SignUp withGoogle={false} />);
    await type('Full name', 'Ananya Iyer');
    await type('Email', 'ananya@example.com');
    await type('Password', PASSWORD);
    await press('Create account');
  }

  it('explains a short password once', async () => {
    show(<SignUp withGoogle={false} />);
    await type('Password', 'short');
    await press('Create account');
    expect(screen.getByLabelText('Full name')).toHaveAccessibleDescription('Enter your name.');
    expect(screen.getByLabelText('Password')).toHaveAccessibleDescription(
      /^\s*Use at least 12 characters\.$/,
    );
  });

  it('shows the API’s field errors beside the field', async () => {
    fetchMock.mockResolvedValue(
      failure(422, 'VALIDATION_FAILED', 'Check.', { password: 'In a data breach.' }),
    );
    await fillIn();
    expect(await screen.findByText('In a data breach.')).toBeVisible();
    expect(screen.getByLabelText('Password')).toHaveFocus();
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  });

  it('leads to "Check your email", can resend once a minute, and can start over', async () => {
    fetchMock.mockImplementation(() => Promise.resolve(checkEmail()));
    await fillIn();
    expect(await screen.findByRole('heading', { name: 'Check your email' })).toHaveFocus();
    expect(document.title).toBe('Check your email · Spendnice');

    await press('Resend email');
    expect(await screen.findByRole('button', { name: /Resend in \d+s/ })).toBeDisabled();
    expect(sent()[1]).toEqual([
      '/api/v1/auth/resend-verification',
      { email: 'ananya@example.com' },
    ]);

    await press('Use a different email');
    expect(screen.getByLabelText('Email')).toHaveValue('');
    expect(screen.getByLabelText('Full name')).toHaveValue('Ananya Iyer');
  });
});

it('ForgotPassword never says whether the account exists', async () => {
  fetchMock.mockResolvedValue(checkEmail());
  show(<ForgotPassword />);
  await type('Email', 'ananya@example.com');
  await press('Send reset link');
  expect(await screen.findByText(/If an account exists for/)).toBeVisible();
});

describe('VerifyEmail', () => {
  const open = (hash: string) => {
    window.history.replaceState(null, '', `/verify-email${hash}`);
    show(<VerifyEmail />);
  };

  it('uses the link once and takes it out of the address bar', async () => {
    fetchMock.mockResolvedValue(done());
    open('#token=abc_-1');
    expect(await screen.findByRole('heading', { name: 'You’re all set' })).toBeVisible();
    expect(sent()).toEqual([['/api/v1/auth/verify-email', { token: 'abc_-1' }]]);
    expect(window.location.hash).toBe('');
  });

  it.each([
    ['check_email', 'Check your email'],
    ['sign_in', 'You’re already verified'],
  ])('swaps an expired link for a new one: %s', async (next_step, title) => {
    fetchMock
      .mockResolvedValueOnce(failure(410, 'LINK_EXPIRED', 'Expired.'))
      .mockResolvedValueOnce(Response.json({ next_step }, { status: 202 }));
    open('#token=old');
    await userEvent.click(await screen.findByRole('button', { name: 'Send a new link' }));
    expect(await screen.findByRole('heading', { name: title })).toBeVisible();
    expect(sent()[1]).toEqual(['/api/v1/auth/renew-verification', { token: 'old' }]);
  });

  it('can try again when offline', async () => {
    fetchMock.mockRejectedValueOnce(new TypeError('offline')).mockResolvedValueOnce(done());
    open('#token=abc');
    await userEvent.click(await screen.findByRole('button', { name: 'Try again' }));
    expect(await screen.findByRole('heading', { name: 'You’re all set' })).toBeVisible();
  });

  it('says when the link has no token', async () => {
    open('');
    expect(await screen.findByRole('heading', { name: 'This link is incomplete' })).toBeVisible();
    expect(fetchMock).not.toHaveBeenCalled();
  });
});

describe('ConfirmEmail', () => {
  const open = (hash: string) => {
    window.history.replaceState(null, '', `/confirm-email${hash}`);
    show(<ConfirmEmail />);
  };

  it('uses the link once and takes it out of the address bar', async () => {
    fetchMock.mockResolvedValue(done());
    open('#token=abc');
    expect(await screen.findByRole('heading', { name: 'Your email has changed' })).toBeVisible();
    expect(sent()).toEqual([['/api/v1/auth/confirm-email', { token: 'abc' }]]);
    expect(window.location.hash).toBe('');
  });

  it('says when the link has expired', async () => {
    fetchMock.mockResolvedValue(failure(410, 'LINK_EXPIRED', 'Expired.'));
    open('#token=old');
    expect(await screen.findByRole('heading', { name: 'This link has expired' })).toBeVisible();
  });

  it('explains a taken address without offering to try again', async () => {
    fetchMock.mockResolvedValue(
      failure(409, 'EMAIL_TAKEN', 'Another account now uses this email.'),
    );
    open('#token=abc');
    expect(await screen.findByText('Another account now uses this email.')).toBeVisible();
    expect(screen.queryByRole('button', { name: 'Try again' })).toBeNull();
  });
});

describe('ResetPassword', () => {
  async function submit(confirmation: string) {
    window.history.replaceState(null, '', '/reset-password#token=abc');
    show(<ResetPassword />);
    await type('New password', PASSWORD);
    await type('Confirm new password', confirmation);
    await press('Save new password');
  }

  it('catches passwords that differ', async () => {
    await submit('something else entirely');
    expect(screen.getByText("Passwords don't match.")).toBeVisible();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it('sends the token and one copy of the password', async () => {
    fetchMock.mockResolvedValue(done());
    await submit(PASSWORD);
    expect(await screen.findByRole('heading', { name: 'Password updated' })).toBeVisible();
    expect(sent()).toEqual([['/api/v1/auth/reset-password', { token: 'abc', password: PASSWORD }]]);
  });

  it('offers a new link when this one has expired', async () => {
    fetchMock.mockResolvedValue(failure(410, 'LINK_EXPIRED', 'Expired.'));
    await submit(PASSWORD);
    expect(await screen.findByRole('link', { name: 'Reset password again' })).toBeVisible();
  });
});

it.each([
  ['', 0],
  ['short', 1],
  ['password12345', 1],
  ['mangomangoman', 2],
  ['seven quiet mangoes', 3],
  ['Seven quiet mangoes!', 4],
])('rates %j as %i', (password, strength) => {
  expect(passwordHint(password).strength).toBe(strength);
});
