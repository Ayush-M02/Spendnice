import { expect, it } from 'vitest';
import type { z } from 'zod';

import { FieldMessage, schemas } from '@/api';

import { formResolver } from './form';

const LONG = 'x'.repeat(500);

async function messagesFor(schema: z.ZodType<object, object>, typed: object) {
  const options = { fields: {}, shouldUseNativeValidation: false };
  const { errors } = await formResolver(schema)(typed, undefined, options);
  return Object.fromEntries(
    Object.entries(errors).map(([field, error]) => [field, (error as { message: string }).message]),
  );
}

it('explains every rule of the profile form in the API’s words', async () => {
  const body = schemas.ProfileUpdateBody;
  expect(await messagesFor(body, { full_name: '', phone: '12345', city: LONG })).toEqual({
    full_name: FieldMessage.NAME_MISSING,
    phone: FieldMessage.PHONE_INVALID,
    city: FieldMessage.CITY_TOO_LONG,
  });
  expect(await messagesFor(body, { full_name: 'A', phone: '', city: '' })).toEqual({});
});

it('explains every rule of the password form in the API’s words', async () => {
  const body = schemas.AuthChangePasswordBody;
  expect(await messagesFor(body, { current_password: '', new_password: 'short' })).toEqual({
    current_password: FieldMessage.PASSWORD_MISSING,
    new_password: FieldMessage.PASSWORD_TOO_SHORT,
  });
  expect(await messagesFor(body, { current_password: 'x', new_password: LONG })).toEqual({
    new_password: FieldMessage.PASSWORD_TOO_LONG,
  });
});
