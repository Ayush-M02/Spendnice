import { ApiError, isErrorEnvelope } from './errors';

export interface ApiRequestOptions extends RequestInit {
  /** Set by `serverApi`. Browser calls use the page's own origin. */
  baseUrl?: string;
}

/** The transport under every generated API function. */
export async function apiFetch<T>(
  path: string,
  { baseUrl = '', ...init }: ApiRequestOptions = {},
): Promise<T> {
  let response: Response;
  let body: unknown;
  try {
    response = await fetch(`${baseUrl}${path}`, { credentials: 'same-origin', ...init });
    body = await readJson(response);
  } catch (cause) {
    if (init.signal?.aborted) throw cause;
    throw new ApiError(0, undefined, { cause });
  }
  if (!response.ok) {
    throw new ApiError(response.status, isErrorEnvelope(body) ? body.error : undefined);
  }
  return body as T;
}

/** The error type the generated hooks report. Orval looks for this name. */
export type ErrorType<_Body> = ApiError;

async function readJson(response: Response): Promise<unknown> {
  // Not JSON when Caddy answers instead of the API.
  if (!response.headers.get('content-type')?.includes('json')) return undefined;
  // The API labels its empty 204 responses as JSON too.
  const text = await response.text();
  return text === '' ? undefined : JSON.parse(text);
}
