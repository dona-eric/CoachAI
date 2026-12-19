/** Erreur renvoyée par l'API FastAPI : `{ "error": "message" }` avec le code HTTP. */
export class ApiError extends Error {
  constructor(
    public readonly status: number,
    message: string,
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

export const NETWORK_ERROR = "L'API est momentanément indisponible. Réessayez dans quelques instants.";

export async function errorFromResponse(response: Response): Promise<ApiError> {
  const data: unknown = await response.json().catch(() => null);
  const message =
    data && typeof data === 'object' && 'error' in data && typeof data.error === 'string'
      ? data.error
      : `Erreur ${response.status}`;
  return new ApiError(response.status, message);
}
