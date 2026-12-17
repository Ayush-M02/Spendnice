import type { UseMutationOptions } from '@tanstack/react-query';
import { useMutation } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, expect, it, vi } from 'vitest';

import { Providers } from '@/components/layout/Providers';

import { ApiError } from './errors';
import { useApiMutation } from './mutation';

const refresh = vi.hoisted(() => vi.fn());
vi.mock('next/navigation', () => ({ useRouter: () => ({ refresh }) }));
beforeEach(() => refresh.mockReset());

const save = vi.fn<(name: string) => Promise<string>>();

/** Shaped like the hooks Orval generates. */
function useSave({ mutation }: { mutation: UseMutationOptions<string, ApiError, string> }) {
  return useMutation({ mutationFn: (name: string) => save(name), ...mutation });
}

function SaveButton({ onError }: { onError?: (error: ApiError) => boolean }) {
  const mutation = useApiMutation(useSave, {
    successMessage: (name) => `Saved ${name}`,
    ...(onError && { onError }),
  });
  return <button onClick={() => mutation.mutate('lunch')}>Save</button>;
}

async function clickSave(onError?: (error: ApiError) => boolean) {
  render(
    <Providers>
      <SaveButton {...(onError && { onError })} />
    </Providers>,
  );
  await userEvent.click(screen.getByRole('button', { name: 'Save' }));
}

/** Radix ignores clicks until it has counted the toast, a moment after drawing it. */
const dismissToast = () =>
  vi.waitFor(() => userEvent.click(screen.getByRole('button', { name: 'Dismiss' })));

it('confirms, refreshes server components, and lets the toast be dismissed', async () => {
  save.mockResolvedValue('lunch');
  await clickSave();
  expect(await screen.findByText('Saved lunch')).toBeVisible();
  expect(refresh).toHaveBeenCalledOnce();
  await dismissToast();
  expect(screen.queryByText('Saved lunch')).not.toBeInTheDocument();
});

it('shows the API message when nothing else handles the error', async () => {
  save.mockRejectedValue(new ApiError(0));
  await clickSave();
  expect(await screen.findByText('Something went wrong. Please try again.')).toBeVisible();
  expect(refresh).not.toHaveBeenCalled();
  await dismissToast();
});

it('stays quiet when the form showed the error', async () => {
  save.mockRejectedValue(new ApiError(422));
  const onError = vi.fn(() => true);
  await clickSave(onError);
  await vi.waitFor(() => expect(onError).toHaveBeenCalledOnce());
  expect(screen.queryByRole('button', { name: 'Dismiss' })).not.toBeInTheDocument();
});
