import { auth } from '@/auth';
import { NETWORK_ERROR } from '@/lib/api-error';
import { API_URL } from '@/lib/backend';

/**
 * Relais navigateur → API FastAPI. Il ajoute le jeton d'accès de la session (qui ne quitte pas le
 * serveur sous forme de cookie lisible) et transmet la réponse telle quelle. Aucune logique métier ici.
 */

// Routes d'authentification réservées au serveur (NextAuth) : jamais appelées depuis le navigateur.
const BLOCKED = ['/auth/login', '/auth/refresh', '/auth/oauth', '/exercises/sync'];
const FORWARDED_RESPONSE_HEADERS = ['content-type', 'cache-control', 'www-authenticate'];

const relay = auth(async request => {
  const path = request.nextUrl.pathname.replace(/^\/api\/v1/, '');
  if (BLOCKED.includes(path)) {
    return Response.json({ error: 'Accès refusé.' }, { status: 403 });
  }

  const headers = new Headers({ Accept: 'application/json' });
  const contentType = request.headers.get('content-type');
  if (contentType) headers.set('Content-Type', contentType);
  if (request.auth?.accessToken && !request.auth.error) {
    headers.set('Authorization', `Bearer ${request.auth.accessToken}`);
  }

  let upstream: Response;
  try {
    upstream = await fetch(`${API_URL}${path}${request.nextUrl.search}`, {
      method: request.method,
      headers,
      body: ['GET', 'HEAD'].includes(request.method) ? undefined : await request.arrayBuffer(),
      cache: 'no-store',
      signal: AbortSignal.timeout(30_000),
    });
  } catch {
    return Response.json({ error: NETWORK_ERROR }, { status: 503 });
  }

  const responseHeaders = new Headers();
  for (const name of FORWARDED_RESPONSE_HEADERS) {
    const value = upstream.headers.get(name);
    if (value) responseHeaders.set(name, value);
  }
  return new Response(upstream.body, { status: upstream.status, headers: responseHeaders });
});

export { relay as DELETE, relay as GET, relay as PATCH, relay as POST, relay as PUT };
