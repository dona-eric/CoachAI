import { Target, Dumbbell, Award, Check, Lock } from 'lucide-react';
import Image from 'next/image';
import { getOnboardedProfile, serverApi } from '@/lib/server-api';
import type { AccountUser, PersonalRecord, TrophyProgress, WorkoutSession, WorkoutStats } from '@/lib/types';
import EditProfileForm from '@/components/profile/EditProfileForm';

const goalLabel: Record<string, string> = {
  'perte-de-poids': '🔥 Perte de poids',
  'prise-de-masse':  '💪 Prise de masse',
  'endurance':       '🏃 Endurance',
  'sante':           '❤️ Santé générale',
};
const levelLabel: Record<string, string> = {
  debutant:     '🟢 Débutant',
  intermediaire:'🟡 Intermédiaire',
  avance:       '🔴 Avancé',
};

/** Lundi (UTC) de la semaine d'une date "YYYY-MM-DD", pour compter les semaines actives. */
function weekStart(date: string): string {
  const day = new Date(`${date.slice(0, 10)}T00:00:00Z`);
  day.setUTCDate(day.getUTCDate() - ((day.getUTCDay() + 6) % 7));
  return day.toISOString().slice(0, 10);
}

export default async function ProfilPage() {
  const profile = await getOnboardedProfile();
  const [account, stats, personalRecords, trophyProgress, sessions] = await Promise.all([
    serverApi<AccountUser>('/users/me'),
    serverApi<WorkoutStats>('/workouts/stats'),
    serverApi<PersonalRecord[]>('/users/me/records'),
    serverApi<TrophyProgress[]>('/users/me/trophies'),
    serverApi<WorkoutSession[]>('/workouts?limit=500'),
  ]);

  const unlockedTrophies = trophyProgress.filter(trophy => trophy.unlocked);
  const activeWeeks = new Set(sessions.map(session => weekStart(session.date))).size;

  const weight = profile.weight ?? 0;
  const height = profile.height ?? 0;
  const bmi = height > 0 && weight > 0 ? (weight / ((height / 100) ** 2)).toFixed(1) : '--';
  const age = profile.age ?? '--';
  const weeklyStreak = profile.weeklyStreak ?? 0;
  const equipment = profile.equipment ?? [];
  const joinDate = account.createdAt
    ? new Date(account.createdAt).toLocaleDateString('fr-FR', { month: 'long', year: 'numeric' })
    : 'Récemment';

  return (
    <div>
      <div className="page-header">
        <h1 className="page-title">👤 Mon Profil</h1>
        <p className="page-subtitle">Vos informations, objectifs et réalisations.</p>
      </div>

      <div className="page-body">
        <div style={{ display: 'grid', gridTemplateColumns: '320px 1fr', gap: 20 }}>
          {/* Left: Profile card */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
            <div className="card" style={{ padding: 28, textAlign: 'center' }}>
              {/* Avatar */}
              <div style={{
                width: 80, height: 80, borderRadius: '50%', margin: '0 auto 16px',
                background: 'linear-gradient(135deg, #065f46, #10b981)',
                display: 'flex', alignItems: 'center', justifyContent: 'center',
                fontSize: '2rem', fontWeight: 700, color: '#000',
                border: '3px solid var(--primary)',
                boxShadow: '0 0 20px rgba(16,185,129,0.3)',
              }}>
                {account.name?.[0]?.toUpperCase()}
              </div>

              <h2 style={{ fontWeight: 800, fontSize: '1.2rem', marginBottom: 4 }}>{account.name}</h2>
              <p style={{ color: 'var(--text-muted)', fontSize: '0.85rem', marginBottom: 16 }}>{account.email}</p>

              <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', justifyContent: 'center', marginBottom: 20 }}>
                <span className="badge badge-green">{levelLabel[profile.level]}</span>
                <span className="badge badge-blue">{goalLabel[profile.goal]}</span>
              </div>

              {/* Streak */}
              <div style={{
                padding: '12px 0', borderRadius: 12,
                background: 'var(--bg-elevated)',
                marginBottom: 16,
              }}>
                <div style={{ fontSize: '1.8rem', fontWeight: 900, color: 'var(--primary)', lineHeight: 1 }}>
                  🔥 {weeklyStreak}
                </div>
                <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', marginTop: 4 }}>semaines respectées</div>
              </div>

              <EditProfileForm initialValues={{
                name: account.name,
                email: account.email,
                age: profile.age,
                height: profile.height,
                weight: profile.weight,
                level: profile.level,
                goal: profile.goal,
                equipment,
              }} />
            </div>

            {/* Physical stats */}
            <div className="card" style={{ padding: 20 }}>
              <h3 style={{ fontWeight: 700, fontSize: '0.9rem', marginBottom: 14 }}>📊 Données physiques</h3>
              {[
                ['Âge', `${age} ans`],
                ['Taille', height > 0 ? `${height} cm` : '--'],
                ['Poids', weight > 0 ? `${weight} kg` : '--'],
                ['IMC', bmi],
                ['Membre depuis', joinDate],
              ].map(([l, v]) => (
                <div key={l} style={{ display: 'flex', justifyContent: 'space-between', padding: '8px 0', borderBottom: '1px solid var(--border)', fontSize: '0.85rem' }}>
                  <span style={{ color: 'var(--text-muted)' }}>{l}</span>
                  <span style={{ fontWeight: 600 }}>{v}</span>
                </div>
              ))}
            </div>

            {/* Equipment */}
            <div className="card" style={{ padding: 20 }}>
              <h3 style={{ fontWeight: 700, fontSize: '0.9rem', marginBottom: 14 }}>🛠️ Équipement disponible</h3>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
                {equipment.length > 0 ? equipment.map(eq => (
                  <span key={eq} className="badge badge-blue" style={{ fontSize: '0.8rem' }}>
                    {eq === 'bodyweight' ? '🤸 Bodyweight' : eq === 'maison' ? '🏠 Maison' : '🏋️ Salle'}
                  </span>
                )) : (
                  <span style={{ color: 'var(--text-muted)', fontSize: '0.8rem' }}>Aucun équipement défini</span>
                )}
              </div>
            </div>
          </div>

          {/* Right: Stats + Badges */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
            {/* Stats globales */}
            <div className="card" style={{ padding: 24 }}>
              <h2 style={{ fontWeight: 700, fontSize: '1rem', marginBottom: 16, display: 'flex', alignItems: 'center', gap: 8 }}>
                <Target size={16} color="var(--primary)" /> Statistiques globales
              </h2>
              <div className="grid-4" style={{ gap: 12 }}>
                {[
                  { label: 'Séances totales', value: stats.totalSessions, color: 'var(--primary)' },
                  { label: 'Calories totales', value: `${stats.totalCalories.toLocaleString('fr-FR')} kcal`, color: '#ef4444' },
                  { label: 'Semaines actives', value: activeWeeks, color: 'var(--blue)' },
                  { label: 'Trophées débloqués', value: `${unlockedTrophies.length}/${trophyProgress.length}`, color: 'var(--gold)' },
                ].map(({ label, value, color }) => (
                  <div key={label} className="stat-card">
                    <div className="stat-label">{label}</div>
                    <div style={{ fontWeight: 800, fontSize: '1.3rem', color, marginTop: 4 }}>{value}</div>
                  </div>
                ))}
              </div>
            </div>

            {/* Badges */}
            <div className="card" style={{ padding: 24 }}>
              <h2 style={{ fontWeight: 700, fontSize: '1rem', marginBottom: 16, display: 'flex', alignItems: 'center', gap: 8 }}>
                <Award size={16} color="var(--gold)" /> Badges & Achievements
              </h2>
              <div className="grid-3" style={{ gap: 12 }}>
                {trophyProgress.map(trophy => (
                  <div key={trophy.id} className="card" style={{
                    padding: 16,
                    opacity: trophy.unlocked ? 1 : 0.68,
                    border: trophy.unlocked ? '1px solid rgba(16,185,129,0.45)' : '1px solid var(--border)',
                    position: 'relative',
                  }}>
                    <div style={{
                      position: 'absolute', top: 10, right: 10, display: 'inline-flex', alignItems: 'center', gap: 4,
                      color: trophy.unlocked ? 'var(--primary)' : 'var(--text-muted)', fontSize: '0.65rem', fontWeight: 800,
                      textTransform: 'uppercase',
                    }}>
                      {trophy.unlocked ? <><Check size={12} /> Débloqué</> : <><Lock size={12} /> Verrouillé</>}
                    </div>
                    {trophy.image && (
                      <Image src={trophy.image} alt="" width={56} height={56} style={{ objectFit: 'contain', float: 'left', marginRight: 10, filter: trophy.unlocked ? 'none' : 'grayscale(1)' }} />
                    )}
                    <div style={{ fontWeight: 800, fontSize: '0.86rem', paddingRight: 70 }}>{trophy.name}</div>
                    <div style={{ color: 'var(--text-muted)', fontSize: '0.72rem', lineHeight: 1.4, marginTop: 4 }}>{trophy.description}</div>
                    <div style={{ clear: 'both', marginTop: 12, height: 5, background: 'var(--bg-elevated)', borderRadius: 99 }}>
                      <div style={{ width: `${trophy.progress}%`, height: '100%', background: trophy.unlocked ? 'var(--primary)' : 'var(--text-muted)', borderRadius: 99 }} />
                    </div>
                    <div style={{ color: trophy.unlocked ? 'var(--primary)' : 'var(--text-muted)', fontSize: '0.7rem', marginTop: 5, fontWeight: trophy.unlocked ? 700 : 500 }}>
                      {trophy.current.toLocaleString('fr-FR')} / {trophy.target.toLocaleString('fr-FR')} atteint
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Records */}
            <div className="card" style={{ padding: 24 }}>
              <h2 style={{ fontWeight: 700, fontSize: '1rem', marginBottom: 16, display: 'flex', alignItems: 'center', gap: 8 }}>
                <Dumbbell size={16} color="var(--blue)" /> Records personnels
              </h2>
              {personalRecords.length > 0 ? (
                <div className="grid-2" style={{ gap: 10 }}>
                  {personalRecords.map(pr => (
                    <div key={pr._id} style={{ padding: '14px 16px', background: 'var(--bg-elevated)', borderRadius: 10 }}>
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 4 }}>
                        <span style={{ fontSize: '0.85rem', fontWeight: 600 }}>{pr.emoji} {pr.exerciseName}</span>
                        <span className="badge badge-gold" style={{ fontSize: '0.7rem' }}>{pr.value}</span>
                      </div>
                      <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>Établi le {pr.date}</div>
                    </div>
                  ))}
                </div>
              ) : (
                <p style={{ color: 'var(--text-muted)', fontSize: '0.85rem' }}>Aucun record personnel pour le moment. Allez vous entraîner ! 💪</p>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
