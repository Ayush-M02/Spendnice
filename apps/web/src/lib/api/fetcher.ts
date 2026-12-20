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
    body = await readBody(response);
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

async function readBody(response: Response): Promise<unknown> {
  if (response.status === 204) return undefined;
  // Not JSON when Caddy answers instead of the API, or when the API sends a file such as a
  // CSV export, which comes back as a File named as the API named it.
  if (!response.headers.get('content-type')?.includes('json')) {
    return response.ok ? readFile(response) : undefined;
  }
  // The API labels its empty 204 responses as JSON too.
  const text = await response.text();
  return text === '' ? undefined : JSON.parse(text);
}

async function readFile(response: Response): Promise<File> {
  const disposition = response.headers.get('content-disposition') ?? '';
  const name = /filename="([^"]+)"/.exec(disposition)?.[1] ?? 'download';
  const type = response.headers.get('content-type') ?? '';
  return new File([await response.blob()], name, { type });
}
