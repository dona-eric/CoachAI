import NextAuth, { CredentialsSignin, type User } from 'next-auth';
import type { JWT } from 'next-auth/jwt';
import Credentials from 'next-auth/providers/credentials';
import GitHub from 'next-auth/providers/github';
import Google from 'next-auth/providers/google';
import { ApiError } from '@/lib/api-error';
import { backendFetch } from '@/lib/backend';

/**
 * NextAuth ne gère plus que la session côté Next.js : les comptes, mots de passe et jetons
 * appartiennent à l'API FastAPI. Le JWT de session (cookie chiffré) transporte les jetons de l'API.
 */

type BackendTokens = {
  access_token: string;
  refresh_token: string;
  expires_in: number;
  user: { id: string; name: string; email: string; image: string | null };
};

class EmailNotVerified extends CredentialsSignin {
  code = 'email_not_verified';
}
class ApiUnavailable extends CredentialsSignin {
  code = 'api_unavailable';
}

const PUBLIC_PATHS = ['/', '/auth', '/conditions', '/confidentialite'];
const GUEST_ONLY_PATHS = ['/auth/login', '/auth/register', '/auth/verify'];
const REFRESH_MARGIN_MS = 30_000;

const matches = (pathname: string, paths: string[]) =>
  paths.some(path => pathname === path || (path !== '/' && pathname.startsWith(`${path}/`)));

function toUser(tokens: BackendTokens): User {
  return { ...tokens.user, backend: tokens };
}

function withTokens(token: JWT, tokens: BackendTokens): JWT {
  return {
    ...token,
    id: tokens.user.id,
    name: tokens.user.name,
    email: tokens.user.email,
    picture: tokens.user.image,
    accessToken: tokens.access_token,
    refreshToken: tokens.refresh_token,
    accessTokenExpires: Date.now() + tokens.expires_in * 1000,
    error: undefined,
  };
}

export const { handlers, auth, signIn, signOut } = NextAuth({
  trustHost: true,
  secret: process.env.AUTH_SECRET,
  session: { strategy: 'jwt' },
  pages: { signIn: '/auth/login', error: '/auth/error' },
  providers: [
    GitHub({ clientId: process.env.GITHUB_ID, clientSecret: process.env.GITHUB_SECRET }),
    Google({ clientId: process.env.GOOGLE_ID, clientSecret: process.env.GOOGLE_SECRET }),
    Credentials({
      name: 'Identifiants',
      credentials: {
        email: { label: 'Email', type: 'email' },
        password: { label: 'Mot de passe', type: 'password' },
      },
      async authorize(credentials) {
        const email = typeof credentials?.email === 'string' ? credentials.email : '';
        const password = typeof credentials?.password === 'string' ? credentials.password : '';
        if (!email || !password) return null;
        try {
          return toUser(await backendFetch<BackendTokens>('/auth/login', { method: 'POST', body: { email, password } }));
        } catch (error) {
          if (error instanceof ApiError && (error.status === 401 || error.status === 422)) return null;
          if (error instanceof ApiError && error.status === 403) throw new EmailNotVerified();
          throw new ApiUnavailable();
        }
      },
    }),
  ],
  callbacks: {
    /** Protection des pages, appelée par proxy.ts. */
    authorized({ auth: session, request: { nextUrl } }) {
      const isLoggedIn = Boolean(session?.user && !session.error);
      if (isLoggedIn && matches(nextUrl.pathname, GUEST_ONLY_PATHS)) {
        return Response.redirect(new URL('/dashboard', nextUrl));
      }
      return isLoggedIn || matches(nextUrl.pathname, PUBLIC_PATHS);
    },

    /** Connexion Google/GitHub : l'API crée ou retrouve le compte et fournit ses jetons. */
    async signIn({ user, account, profile }) {
      if (!account || account.provider === 'credentials') return true;
      try {
        const tokens = await backendFetch<BackendTokens>('/auth/oauth', {
          method: 'POST',
          internal: true,
          body: {
            provider: account.provider,
            providerAccountId: account.providerAccountId,
            email: user.email,
            // Seul Google certifie l'email ; un compte existant n'est lié que dans ce cas.
            emailVerified: account.provider === 'google' && profile?.email_verified === true,
            name: user.name,
            image: user.image,
          },
        });
        user.backend = tokens;
        return true;
      } catch (error) {
        const code = error instanceof ApiError && error.status === 409 ? 'OAuthAccountNotLinked' : 'ApiUnavailable';
        return `/auth/error?error=${code}`;
      }
    },

    async jwt({ token, user }) {
      if (user?.backend) return withTokens(token, user.backend);
      if (!token.refreshToken) return token;
      if (token.accessTokenExpires && Date.now() < token.accessTokenExpires - REFRESH_MARGIN_MS) return token;
      try {
        const tokens = await backendFetch<BackendTokens>('/auth/refresh', {
          method: 'POST',
          body: { refresh_token: token.refreshToken },
        });
        return withTokens(token, tokens);
      } catch (error) {
        // API momentanément injoignable : on garde la session, le prochain appel réessaiera.
        if (error instanceof ApiError && error.status === 503) return token;
        return { ...token, error: 'RefreshTokenError' };
      }
    },

    async session({ session, token }) {
      // Le jeton d'accès sert au relais /api/v1 et aux Server Components ;
      // le jeton de rafraîchissement reste dans le cookie chiffré.
      session.user.id = token.id ?? '';
      session.accessToken = token.accessToken;
      session.error = token.error;
      return session;
    },
  },
});
