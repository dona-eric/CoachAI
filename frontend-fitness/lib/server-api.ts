import 'server-only';
import { redirect } from 'next/navigation';
import { auth } from '@/auth';
import { ApiError } from '@/lib/api-error';
import { backendFetch } from '@/lib/backend';
import type { UserProfile } from '@/lib/types';

/**
 * Lecture de l'API depuis un Server Component, avec le jeton de l'utilisateur connecté.
 * Sans session valide (ou si l'API répond 401), redirige vers la page de connexion.
 */
export async function serverApi<T>(path: string): Promise<T> {
  const session = await auth();
  if (!session?.accessToken || session.error) redirect('/auth/login');
  try {
    return await backendFetch<T>(path, { token: session.accessToken });
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) redirect('/auth/login');
    throw error;
  }
}

/** Profil de l'utilisateur ; redirige vers l'onboarding s'il n'existe pas encore ou n'est pas terminé. */
export async function getOnboardedProfile(): Promise<UserProfile> {
  let profile: UserProfile;
  try {
    profile = await serverApi<UserProfile>('/users/me/profile');
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) redirect('/onboarding');
    throw error;
  }
  if (!profile.onboardingDone) redirect('/onboarding');
  return profile;
}
