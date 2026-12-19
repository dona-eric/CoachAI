// Protège les pages (callback `authorized` de auth.ts) et rafraîchit le cookie de session
// quand le jeton d'accès de l'API a expiré.
export { auth as proxy } from '@/auth';

export const config = {
  matcher: ['/((?!api|_next/static|_next/image|favicon.ico).*)'],
};
