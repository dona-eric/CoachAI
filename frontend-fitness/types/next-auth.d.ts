import 'next-auth';
import 'next-auth/jwt';

type BackendTokens = {
  access_token: string;
  refresh_token: string;
  expires_in: number;
  user: { id: string; name: string; email: string; image: string | null };
};

declare module 'next-auth' {
  interface User {
    id?: string;
    /** Jetons de l'API, présents uniquement pendant la connexion. */
    backend?: BackendTokens;
  }

  interface Session {
    user: { id: string; name?: string | null; email?: string | null; image?: string | null };
    accessToken?: string;
    error?: 'RefreshTokenError';
  }

  interface Profile {
    email_verified?: boolean;
  }
}

declare module 'next-auth/jwt' {
  interface JWT {
    id?: string;
    accessToken?: string;
    refreshToken?: string;
    accessTokenExpires?: number;
    error?: 'RefreshTokenError';
  }
}
