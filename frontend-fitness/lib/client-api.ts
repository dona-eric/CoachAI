import { ApiError, NETWORK_ERROR, errorFromResponse } from '@/lib/api-error';

type ClientRequest = {
  method?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE';
  body?: unknown;
  signal?: AbortSignal;
};

/**
 * Appel navigateur → API FastAPI, via le relais /api/v1 de Next.js (qui ajoute le jeton de session).
 * `path` est le chemin FastAPI sans préfixe, ex. "/workouts/stats".
 */
export async function api<T>(path: string, { method = 'GET', body, signal }: ClientRequest = {}): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api/v1${path}`, {
      method,
      headers: body === undefined ? undefined : { 'Content-Type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal,
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') throw error;
    throw new ApiError(503, NETWORK_ERROR);
  }
  if (!response.ok) throw await errorFromResponse(response);
  return (response.status === 204 ? null : await response.json()) as T;
}

/** Message lisible pour l'utilisateur, quelle que soit l'erreur. */
export function errorMessage(error: unknown, fallback = 'Une erreur est survenue.'): string {
  return error instanceof ApiError ? error.message : fallback;
}

export { ApiError };
