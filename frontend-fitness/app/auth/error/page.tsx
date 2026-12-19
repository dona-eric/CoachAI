import Link from 'next/link';
import { AlertCircle } from 'lucide-react';

// Codes transmis par NextAuth (?error=...) et par le callback signIn de auth.ts.
const MESSAGES: Record<string, { title: string; text: string }> = {
  OAuthAccountNotLinked: {
    title: 'Compte déjà existant',
    text: 'Un compte existe déjà avec cet email. Connectez-vous avec la méthode utilisée lors de votre inscription.',
  },
  ApiUnavailable: {
    title: 'Service indisponible',
    text: 'Le service est momentanément indisponible. Réessayez dans quelques instants.',
  },
  AccessDenied: {
    title: 'Accès refusé',
    text: 'La connexion a été refusée. Si le problème persiste, essayez une autre méthode de connexion.',
  },
  Verification: {
    title: 'Lien expiré',
    text: "Ce lien de connexion n'est plus valide. Demandez-en un nouveau.",
  },
  Configuration: {
    title: 'Connexion impossible',
    text: "La connexion n'est pas disponible pour le moment, en raison d'un problème de configuration du serveur.",
  },
};

const DEFAULT_MESSAGE = {
  title: 'Connexion impossible',
  text: 'Une erreur est survenue pendant la connexion. Veuillez réessayer.',
};

export default async function AuthErrorPage({ searchParams }: PageProps<'/auth/error'>) {
  const { error } = await searchParams;
  const code = typeof error === 'string' ? error : '';
  const { title, text } = MESSAGES[code] ?? DEFAULT_MESSAGE;

  return (
    <div style={{ minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center', padding: 20 }}>
      <div className="card" style={{ padding: 40, maxWidth: 420, width: '100%', textAlign: 'center' }}>
        <AlertCircle size={52} color="#ef4444" style={{ margin: '0 auto 20px' }} />
        <h1 style={{ fontSize: '1.5rem', fontWeight: 800, marginBottom: 12 }}>{title}</h1>
        <p role="alert" style={{ color: 'var(--text-secondary)', marginBottom: 28, fontSize: '0.9rem', lineHeight: 1.6 }}>
          {text}
        </p>
        <Link href="/auth/login" className="btn btn-primary" style={{ width: '100%', justifyContent: 'center' }}>
          Retour à la connexion
        </Link>
      </div>
    </div>
  );
}
