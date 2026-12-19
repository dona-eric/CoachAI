'use client';
import { useEffect, useState } from 'react';
import { useSearchParams } from 'next/navigation';
import Link from 'next/link';
import { CheckCircle, XCircle } from 'lucide-react';
import { motion } from 'framer-motion';
import { api, errorMessage } from '@/lib/client-api';

type VerifyResult = { status: 'success' | 'error'; message: string };

// Un lien ne sert qu'une fois : on mutualise la requête pour que le double montage
// des effets en développement (Strict Mode) ne la consomme pas deux fois.
const pendingVerifications = new Map<string, Promise<VerifyResult>>();

function verifyEmail(token: string, email: string): Promise<VerifyResult> {
  const key = `${email}\n${token}`;
  let pending = pendingVerifications.get(key);
  if (!pending) {
    pending = api<{ message: string }>('/auth/verify-email', { method: 'POST', body: { token, email } })
      .then(data => ({ status: 'success' as const, message: data.message || 'Email vérifié avec succès.' }))
      .catch(error => ({ status: 'error' as const, message: errorMessage(error, 'Erreur lors de la vérification.') }));
    pendingVerifications.set(key, pending);
  }
  return pending;
}

export default function VerifyEmailPage() {
  const searchParams = useSearchParams();
  const token = searchParams.get('token');
  const email = searchParams.get('email');
  const linkIsValid = Boolean(token && email);

  const [result, setResult] = useState<VerifyResult | null>(null);
  const [resendMessage, setResendMessage] = useState('');
  const [resending, setResending] = useState(false);

  useEffect(() => {
    if (!token || !email) return;
    let ignore = false;
    verifyEmail(token, email).then(outcome => { if (!ignore) setResult(outcome); });
    return () => { ignore = true; };
  }, [token, email]);

  const status = linkIsValid ? result?.status ?? 'loading' : 'error';
  const message = resendMessage
    || (linkIsValid ? result?.message ?? 'Vérification en cours...' : 'Lien invalide ou incomplet.');

  const resend = async () => {
    if (!email) return;
    setResending(true);
    try {
      await api('/auth/resend-verification', { method: 'POST', body: { email } });
      setResendMessage('Si votre compte est encore en attente, un nouvel email vient d’être envoyé.');
    } catch (error) {
      setResendMessage(errorMessage(error, "L'email n'a pas pu être renvoyé."));
    } finally {
      setResending(false);
    }
  };

  return (
    <div style={{ minHeight: '100vh', display: 'flex', alignItems: 'center', justifyContent: 'center', padding: 20 }}>
      <motion.div 
        initial={{ opacity: 0, scale: 0.95 }}
        animate={{ opacity: 1, scale: 1 }}
        className="card" 
        style={{ padding: 40, maxWidth: 400, width: '100%', textAlign: 'center' }}
      >
        <div style={{ marginBottom: 20 }}>
          {status === 'loading' && (
            <svg width={48} height={48} viewBox="0 0 16 16" style={{ animation: 'spin 1s linear infinite', margin: '0 auto' }}>
              <circle cx={8} cy={8} r={6} fill="none" stroke="var(--primary)" strokeWidth={2} strokeDasharray="28 8" />
            </svg>
          )}
          {status === 'success' && <CheckCircle size={56} color="var(--primary)" style={{ margin: '0 auto' }} />}
          {status === 'error' && <XCircle size={56} color="#ef4444" style={{ margin: '0 auto' }} />}
        </div>
        
        <h1 style={{ fontSize: '1.5rem', fontWeight: 800, marginBottom: 12 }}>
          {status === 'loading' ? 'Vérification...' : status === 'success' ? 'Compte vérifié !' : 'Erreur de vérification'}
        </h1>
        
        <p style={{ color: 'var(--text-secondary)', marginBottom: 30, fontSize: '0.9rem', lineHeight: 1.5 }}>
          {message}
        </p>

        {status !== 'loading' && (
          <>
            {status === 'error' && email && (
              <button onClick={resend} className="btn btn-ghost" disabled={resending} style={{ width: '100%', justifyContent: 'center', marginBottom: 10 }}>
                {resending ? 'Envoi...' : 'Renvoyer l’email'}
              </button>
            )}
            <Link href="/auth/login" className="btn btn-primary" style={{ width: '100%', justifyContent: 'center' }}>
              Aller à la connexion
            </Link>
          </>
        )}
      </motion.div>
      <style>{`
        @keyframes spin { to { transform: rotate(360deg); } }
      `}</style>
    </div>
  );
}
