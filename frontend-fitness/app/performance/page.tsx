import { TrendingUp, TrendingDown, Trophy, Activity, Flame, Dumbbell } from 'lucide-react';
import { serverApi } from '@/lib/server-api';
import type { PerformanceData, WorkoutSession } from '@/lib/types';
import ExerciseProgressExplorer from '@/components/performance/ExerciseProgressExplorer';

// Simple SVG line chart
function LineChart({
  data, color, height = 120,
}: { data: { date: string; value: number }[]; color: string; height?: number }) {
  const w = 600, h = height, pad = 20;
  if (data.length < 2) {
    return (
      <div style={{ height, display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--text-muted)', fontSize: '0.8rem' }}>
        Pas assez de données
      </div>
    );
  }
  const vals = data.map(d => d.value);
  const min = Math.min(...vals) - 1;
  const max = Math.max(...vals) + 1;
  const xStep = (w - pad * 2) / (data.length - 1);
  const yScale = (v: number) => h - pad - ((v - min) / (max - min)) * (h - pad * 2);

  const pts = data.map((d, i) => `${pad + i * xStep},${yScale(d.value)}`).join(' ');
  const area = `M ${pad},${h - pad} ` + data.map((d, i) => `L ${pad + i * xStep},${yScale(d.value)}`).join(' ') + ` L ${pad + (data.length - 1) * xStep},${h - pad} Z`;

  return (
    <svg viewBox={`0 0 ${w} ${h}`} style={{ width: '100%', height }} preserveAspectRatio="none">
      <defs>
        <linearGradient id={`grad-${color}`} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor={color} stopOpacity="0.3" />
          <stop offset="100%" stopColor={color} stopOpacity="0" />
        </linearGradient>
      </defs>
      <path d={area} fill={`url(#grad-${color})`} />
      <polyline points={pts} fill="none" stroke={color} strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
      {data.map((d, i) => (
        <circle key={i} cx={pad + i * xStep} cy={yScale(d.value)} r="3.5" fill={color} />
      ))}
    </svg>
  );
}

function BarChart({ data }: { data: { label: string; value: number; max: number }[] }) {
  if (data.length === 0) {
    return <div style={{ color: 'var(--text-muted)', fontSize: '0.8rem' }}>Aucune donnée récente</div>;
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
      {data.map(({ label, value, max }) => (
        <div key={label}>
          <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: 4, fontSize: '0.8rem' }}>
            <span style={{ color: 'var(--text-secondary)' }}>{label}</span>
            <span style={{ fontWeight: 700, color: 'var(--primary)' }}>{value} kcal</span>
          </div>
          <div className="progress-track" style={{ height: 8 }}>
            <div className="progress-fill" style={{ width: `${Math.min((value / max) * 100, 100)}%` }} />
          </div>
        </div>
      ))}
    </div>
  );
}

const HISTORY_LIMIT = 100;

export default async function PerformancePage() {
  const [performance, sessionHistory] = await Promise.all([
    serverApi<PerformanceData>('/workouts/performance'),
    serverApi<WorkoutSession[]>(`/workouts?limit=${HISTORY_LIMIT}`),
  ]);
  const {
    totalSessions, totalCalories, avgDuration, weightDelta,
    exerciseProgress, personalRecords, muscleProgress,
  } = performance;

  const weeklyCalData = performance.recentCalories.map(session => ({
    label: new Date(session.date).toLocaleDateString('fr-FR', { weekday: 'short' }),
    value: session.calories,
    max: 400,
  }));
  const chartData = performance.weightHistory;
  const maxPlannedExercises = Math.max(1, ...muscleProgress.map(muscle => muscle.plannedExercises));

  return (
    <div>
      <div className="page-header">
        <h1 className="page-title">📈 Performance & Statistiques</h1>
        <p className="page-subtitle">Visualisez votre progression sur {totalSessions} séances enregistrées.</p>
      </div>

      <div className="page-body">
        {/* KPI Row */}
        <div className="grid-4" style={{ gap: 12, marginBottom: 24 }}>
          {[
            { label: 'Séances totales', value: totalSessions, unit: '', icon: Dumbbell, color: 'var(--primary)' },
            { label: 'Calories brûlées', value: totalCalories.toLocaleString('fr-FR'), unit: 'kcal', icon: Flame, color: '#ef4444' },
            { label: 'Durée moyenne', value: avgDuration, unit: 'min', icon: Activity, color: 'var(--blue)' },
            { label: 'Évolution poids', value: weightDelta.toFixed(1), unit: 'kg', icon: weightDelta <= 0 ? TrendingDown : TrendingUp, color: weightDelta <= 0 ? 'var(--primary)' : '#ef4444' },
          ].map(({ label, value, unit, icon: Icon, color }) => (
            <div key={label} className="stat-card card-glow">
              <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                <div className="stat-label">{label}</div>
                <div style={{ width: 30, height: 30, borderRadius: 8, background: `${color}20`, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
                  <Icon size={14} color={color} />
                </div>
              </div>
              <div className="stat-value" style={{ color }}>
                {value}<span style={{ fontSize: '0.85rem', color: 'var(--text-muted)', fontWeight: 500, marginLeft: 3 }}>{unit}</span>
              </div>
            </div>
          ))}
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 20, marginBottom: 20 }}>
          {/* Weight chart */}
          <div className="card" style={{ padding: 24 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16 }}>
              <h2 style={{ fontWeight: 700, fontSize: '1rem' }}>Évolution du poids</h2>
              <span className="badge badge-green">{weightDelta > 0 ? '+' : ''}{weightDelta.toFixed(1)} kg</span>
            </div>
            <LineChart data={chartData} color="var(--primary)" height={140} />
            {chartData.length >= 2 && (
              <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.72rem', color: 'var(--text-muted)', marginTop: 8 }}>
                <span>{chartData[0].date}</span>
                <span>{chartData[chartData.length - 1].date}</span>
              </div>
            )}
          </div>

          {/* Calories per session */}
          <div className="card" style={{ padding: 24 }}>
            <h2 style={{ fontWeight: 700, fontSize: '1rem', marginBottom: 16 }}>Calories brûlées (7 dernières séances)</h2>
            <BarChart data={[...weeklyCalData].reverse()} />
          </div>
        </div>

        {/* Exercise progression */}
        <ExerciseProgressExplorer exercises={exerciseProgress.map(exercise => ({
          exerciseId: exercise.id,
          exerciseName: exercise.name,
          sessions: exercise.sessions,
          totalVolume: exercise.totalVolume,
          bestWeight: exercise.bestWeight,
          bestReps: exercise.totalReps,
        }))} />

        <div className="card" style={{ padding: 24, marginBottom: 20 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 16 }}>
            <div>
              <h2 style={{ fontWeight: 700, fontSize: '1rem', marginBottom: 4 }}>Progression par exercice</h2>
              <p style={{ color: 'var(--text-muted)', fontSize: '0.78rem' }}>
                Basée sur les séries réellement terminées.
              </p>
            </div>
            <span className="badge badge-blue">{exerciseProgress.length} exercices suivis</span>
          </div>
          {exerciseProgress.length > 0 ? (
            <div style={{ overflowX: 'auto' }}>
              <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.82rem' }}>
                <thead>
                  <tr style={{ color: 'var(--text-muted)', textAlign: 'left', borderBottom: '1px solid var(--border)' }}>
                    <th style={{ padding: '10px 8px' }}>Exercice</th>
                    <th style={{ padding: '10px 8px' }}>Séances</th>
                    <th style={{ padding: '10px 8px' }}>Séries</th>
                    <th style={{ padding: '10px 8px' }}>Répétitions</th>
                    <th style={{ padding: '10px 8px' }}>Meilleure charge</th>
                    <th style={{ padding: '10px 8px', textAlign: 'right' }}>Volume total</th>
                  </tr>
                </thead>
                <tbody>
                  {exerciseProgress.map(exercise => {
                    const delta = exercise.latestVolume - exercise.previousVolume;
                    return (
                      <tr key={exercise.id} style={{ borderBottom: '1px solid var(--border)' }}>
                        <td style={{ padding: '12px 8px', fontWeight: 700 }}>{exercise.name}</td>
                        <td style={{ padding: '12px 8px' }}>{exercise.sessions}</td>
                        <td style={{ padding: '12px 8px' }}>{exercise.totalSets}</td>
                        <td style={{ padding: '12px 8px' }}>{exercise.totalReps || '—'}</td>
                        <td style={{ padding: '12px 8px' }}>{exercise.bestWeight > 0 ? `${exercise.bestWeight} kg` : 'Poids du corps'}</td>
                        <td style={{ padding: '12px 8px', textAlign: 'right', color: 'var(--primary)', fontWeight: 700 }}>
                          {exercise.totalVolume > 0 ? `${Math.round(exercise.totalVolume).toLocaleString('fr-FR')} kg` : '—'}
                          <span style={{ display: 'block', color: delta >= 0 ? 'var(--primary)' : '#ef4444', fontSize: '0.7rem', fontWeight: 500 }}>
                            {delta > 0 ? `+${Math.round(delta)} cette séance` : delta < 0 ? `${Math.round(delta)} cette séance` : 'stable'}
                          </span>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          ) : (
            <div style={{ color: 'var(--text-muted)', fontSize: '0.85rem' }}>
              Terminez votre première séance pour commencer à suivre vos performances.
            </div>
          )}
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 20 }}>
          {/* Personal records */}
          <div className="card" style={{ padding: 24 }}>
            <h2 style={{ fontWeight: 700, fontSize: '1rem', marginBottom: 16, display: 'flex', alignItems: 'center', gap: 8 }}>
              <Trophy size={17} color="var(--gold)" /> Records personnels
            </h2>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              {personalRecords.length > 0 ? personalRecords.map(pr => (
                <div key={pr._id} style={{
                  display: 'flex', alignItems: 'center', gap: 12,
                  padding: '12px 16px', background: 'var(--bg-elevated)', borderRadius: 10,
                }}>
                  <span style={{ fontSize: '1.5rem' }}>{pr.emoji}</span>
                  <div style={{ flex: 1 }}>
                    <div style={{ fontWeight: 600, fontSize: '0.88rem' }}>{pr.exerciseName}</div>
                    <div style={{ fontSize: '0.72rem', color: 'var(--text-muted)' }}>{pr.date}</div>
                  </div>

                  <span className="badge badge-gold">{pr.value}</span>
                </div>
              )) : (
                <div style={{ color: 'var(--text-muted)', fontSize: '0.85rem' }}>Aucun record pour le moment.</div>
              )}
            </div>
          </div>

          <div className="card" style={{ padding: 24 }}>
            <h2 style={{ fontWeight: 700, fontSize: '1rem', marginBottom: 16 }}>Muscles ciblés par le plan</h2>
            {muscleProgress.length > 0 ? (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                {muscleProgress.map(({ name, plannedExercises }) => (
                  <div key={name}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.8rem', marginBottom: 4 }}>
                      <span style={{ textTransform: 'capitalize' }}>{name}</span>
                      <span style={{ color: 'var(--text-muted)' }}>{plannedExercises} exercices</span>
                    </div>
                    <div className="progress-track" style={{ height: 7 }}>
                      <div className="progress-fill" style={{ width: `${Math.min((plannedExercises / maxPlannedExercises) * 100, 100)}%` }} />
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <div style={{ color: 'var(--text-muted)', fontSize: '0.85rem' }}>Aucun muscle associé au plan actif.</div>
            )}
          </div>

          {/* Session history */}
          <div className="card" style={{ padding: 24 }}>
            <h2 style={{ fontWeight: 700, fontSize: '1rem', marginBottom: 16 }}>Historique des séances</h2>
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8, maxHeight: 320, overflowY: 'auto' }}>
              {sessionHistory.length > 0 ? sessionHistory.map(s => (
                <div key={s._id} style={{
                  display: 'flex', alignItems: 'center', gap: 10,
                  padding: '10px 14px', background: 'var(--bg-elevated)', borderRadius: 10,
                }}>
                  <div style={{
                    width: 8, height: 8, borderRadius: '50%', flexShrink: 0,
                    background: s.mood >= 4 ? 'var(--primary)' : s.mood >= 3 ? 'var(--gold)' : '#ef4444',
                  }} />
                  <div style={{ flex: 1 }}>
                    <div style={{ fontWeight: 600, fontSize: '0.82rem' }}>{s.planName || 'Séance libre'}</div>
                    <div style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>{s.date}</div>
                  </div>
                  <div style={{ textAlign: 'right', fontSize: '0.78rem' }}>
                    <div style={{ color: 'var(--primary)', fontWeight: 700 }}>{s.calories} kcal</div>
                    <div style={{ color: 'var(--text-muted)' }}>{s.duration} min</div>
                  </div>
                </div>
              )) : (
                <div style={{ color: 'var(--text-muted)', fontSize: '0.85rem' }}>Aucune séance enregistrée.</div>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
