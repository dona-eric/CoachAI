import 'server-only';
import { ApiError, NETWORK_ERROR, errorFromResponse } from '@/lib/api-error';

/** URL de l'API FastAPI, préfixe de version compris (ex. http://localhost:8000/api/v1). */
export const API_URL = (process.env.API_URL ?? 'http://localhost:8000/api/v1').replace(/\/$/, '');

type BackendRequest = {
  method?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE';
  body?: unknown;
  token?: string;
  /** Ajoute X-Internal-Secret (routes réservées au serveur Next.js, ex. /auth/oauth). */
  internal?: boolean;
};

/** Appel serveur → FastAPI. Lève ApiError (code HTTP de l'API, ou 503 si elle est injoignable). */
export async function backendFetch<T>(path: string, { method = 'GET', body, token, internal }: BackendRequest = {}): Promise<T> {
  const headers = new Headers({ Accept: 'application/json' });
  if (body !== undefined) headers.set('Content-Type', 'application/json');
  if (token) headers.set('Authorization', `Bearer ${token}`);
  if (internal) headers.set('X-Internal-Secret', process.env.INTERNAL_API_SECRET ?? '');

  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
      cache: 'no-store',
      signal: AbortSignal.timeout(30_000),
    });
  } catch {
    throw new ApiError(503, NETWORK_ERROR);
  }
  if (!response.ok) throw await errorFromResponse(response);
  return (response.status === 204 ? null : await response.json()) as T;
}
