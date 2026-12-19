import { Bot, MessageSquare, Zap, ChevronRight } from 'lucide-react';
import { getOnboardedProfile, serverApi } from '@/lib/server-api';
import type { UserTrainingPlan, WorkoutStats } from '@/lib/types';

const goalLabel: Record<string, string> = {
  'perte-de-poids': '🔥 Perte de poids',
  'prise-de-masse': '💪 Prise de masse',
  'endurance':      '🏃 Endurance',
  'sante':          '❤️ Santé générale',
};
const levelLabel: Record<string, string> = {
  debutant:      'Débutant',
  intermediaire: 'Intermédiaire',
  avance:        'Avancé',
};

const quickQuestions = [
  'Comment progresser en pompes ?',
  'Que manger avant l\'entraînement ?',
  'Mes muscles sont douloureux, je peux m\'entraîner ?',
  'Comment créer un plan de perte de poids ?',
  'Combien de protéines par jour pour moi ?',
  'Comment éviter le surentraînement ?',
];

export default async function CoachingPage() {
  const profile = await getOnboardedProfile();
  const [stats, plans] = await Promise.all([
    serverApi<WorkoutStats>('/workouts/stats'),
    serverApi<UserTrainingPlan[]>('/training-plans'),
  ]);

  const activePlan = plans.find(plan => plan.id === profile.activePlanId) ?? plans[0];
  const lastSession = stats.recentSessions[0];
  const profileSummary = [
    levelLabel[profile.level],
    profile.age ? `${profile.age} ans` : null,
    profile.weight ? `${profile.weight} kg` : null,
  ].filter(Boolean).join(', ');
  const lastSessionSummary = lastSession
    ? `${new Date(lastSession.date).toLocaleDateString('fr-FR', { day: 'numeric', month: 'short' })} · ${lastSession.duration} min · ${lastSession.calories} kcal`
    : 'Aucune séance pour le moment';

  const context = [
    ['Profil', profileSummary || '—'],
    ['Objectif', goalLabel[profile.goal] ?? '—'],
    ['Plan actif', activePlan?.name ?? 'Aucun plan actif'],
    ['Série', `🔥 ${stats.streak} jour${stats.streak > 1 ? 's' : ''}`],
    ['Dernière séance', lastSessionSummary],
  ];

  return (
    <div>
      <div className="page-header">
        <h1 className="page-title">🤖 Coaching IA</h1>
        <p className="page-subtitle">Bientôt : un coach qui répond à vos questions à partir de vos données d&apos;entraînement.</p>
      </div>

      <div className="page-body">
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 300px', gap: 20 }}>
          {/* Chat interface */}
          <div className="card" style={{ overflow: 'hidden', display: 'flex', flexDirection: 'column', height: 600 }}>
            {/* Chat header */}
            <div style={{
              padding: '16px 20px', borderBottom: '1px solid var(--border)',
              display: 'flex', alignItems: 'center', gap: 12,
              background: 'var(--bg-elevated)',
            }}>
              <div style={{
                width: 40, height: 40, borderRadius: '50%',
                background: 'linear-gradient(135deg, #065f46, #10b981)',
                display: 'flex', alignItems: 'center', justifyContent: 'center',
              }}>
                <Bot size={20} color="#000" />
              </div>
              <div>
                <div style={{ fontWeight: 700 }}>Coach IA</div>
                <div style={{ display: 'flex', alignItems: 'center', gap: 5, fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                  <div style={{ width: 6, height: 6, borderRadius: '50%', background: 'var(--text-muted)' }} />
                  Bientôt disponible
                </div>
              </div>
            </div>

            {/* Messages */}
            <div style={{ flex: 1, overflowY: 'auto', padding: 20, display: 'flex', flexDirection: 'column', gap: 16 }}>
              <div style={{ margin: 'auto', maxWidth: 420, textAlign: 'center', color: 'var(--text-muted)', lineHeight: 1.6 }}>
                Le coach IA n&apos;est pas encore disponible. Il utilisera les informations ci-contre pour personnaliser ses réponses.
              </div>
            </div>

            {/* Input area */}
            <div style={{ padding: '16px 20px', borderTop: '1px solid var(--border)', background: 'var(--bg-elevated)' }}>
              <div style={{ display: 'flex', gap: 10 }}>
                <input
                  className="input"
                  placeholder="Bientôt disponible"
                  aria-label="Question au coach (bientôt disponible)"
                  style={{ flex: 1 }}
                  disabled
                />
                <button className="btn btn-primary" style={{ flexShrink: 0 }} disabled>
                  <Zap size={16} /> Envoyer
                </button>
              </div>
              <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)', marginTop: 8, textAlign: 'center' }}>
                🔒 Fonctionnalité en préparation
              </div>
            </div>
          </div>

          {/* Right sidebar */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
            {/* Quick questions */}
            <div className="card" style={{ padding: 20 }}>
              <h3 style={{ fontWeight: 700, fontSize: '0.9rem', marginBottom: 14, display: 'flex', alignItems: 'center', gap: 6 }}>
                <MessageSquare size={15} color="var(--primary)" /> Questions rapides
              </h3>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                {quickQuestions.map(q => (
                  <button key={q} disabled style={{
                    padding: '10px 12px', background: 'var(--bg-elevated)',
                    border: '1px solid var(--border)', borderRadius: 8,
                    cursor: 'not-allowed', textAlign: 'left', fontSize: '0.8rem',
                    color: 'var(--text-secondary)', transition: 'all 0.15s',
                    display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 6,
                  }}>
                    <span>{q}</span>
                    <ChevronRight size={12} style={{ flexShrink: 0 }} />
                  </button>
                ))}
              </div>
            </div>

            {/* Context */}
            <div className="card" style={{ padding: 20 }}>
              <h3 style={{ fontWeight: 700, fontSize: '0.9rem', marginBottom: 12 }}>📋 Contexte partagé</h3>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 8, fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
                {context.map(([l, v]) => (
                  <div key={l} style={{ display: 'flex', justifyContent: 'space-between', gap: 12, padding: '6px 0', borderBottom: '1px solid var(--border)' }}>
                    <span style={{ fontWeight: 600 }}>{l}</span>
                    <span style={{ textAlign: 'right' }}>{v}</span>
                  </div>
                ))}
              </div>
              <p style={{ fontSize: '0.72rem', color: 'var(--text-muted)', marginTop: 10, lineHeight: 1.4 }}>
                Le coach IA utilisera ces informations pour personnaliser ses réponses.
              </p>
            </div>
          </div>
        </div>
      </div>

    </div>
  );
}
