'use client';

import { useEffect, useState } from 'react';
import { api } from '@/lib/client-api';
import type { ExerciseProgress } from '@/lib/types';

interface ExerciseSummary {
  exerciseId: string;
  exerciseName: string;
  sessions: number;
  totalVolume: number;
  bestWeight: number;
  bestReps: number;
}

/** Résultat d'un chargement, rattaché à l'exercice demandé pour ignorer les réponses périmées. */
type LoadedDetail = { exerciseId: string; detail: ExerciseProgress | null };

export default function ExerciseProgressExplorer({ exercises }: { exercises: ExerciseSummary[] }) {
  const [selectedId, setSelectedId] = useState(exercises[0]?.exerciseId ?? '');
  const [loaded, setLoaded] = useState<LoadedDetail | null>(null);

  useEffect(() => {
    if (!selectedId) return;
    const controller = new AbortController();
    api<{ exercises: ExerciseProgress[] }>(`/workouts/progress?exerciseId=${encodeURIComponent(selectedId)}`, { signal: controller.signal })
      .then(data => setLoaded({ exerciseId: selectedId, detail: data.exercises[0] ?? null }))
      .catch(error => {
        if (controller.signal.aborted) return;
        console.error('[PERFORMANCE] Failed to load exercise progress:', error);
        setLoaded({ exerciseId: selectedId, detail: null });
      });
    return () => controller.abort();
  }, [selectedId]);

  const loading = Boolean(selectedId) && loaded?.exerciseId !== selectedId;
  const detail = loaded?.exerciseId === selectedId ? loaded.detail : null;

  return (
    <div className="card" style={{ padding: 24, marginBottom: 20 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 12, marginBottom: 16, flexWrap: 'wrap' }}>
        <div>
          <h2 style={{ fontWeight: 700, fontSize: '1rem', marginBottom: 4 }}>Détail d&apos;un exercice</h2>
          <p style={{ color: 'var(--text-muted)', fontSize: '0.78rem' }}>Historique calculé depuis vos séries enregistrées.</p>
        </div>
        <select className="input" value={selectedId} onChange={event => setSelectedId(event.target.value)} style={{ maxWidth: 260 }}>
          {exercises.map(exercise => <option key={exercise.exerciseId} value={exercise.exerciseId}>{exercise.exerciseName}</option>)}
        </select>
      </div>

      {!exercises.length ? (
        <div style={{ color: 'var(--text-muted)', fontSize: '0.85rem' }}>Aucune progression disponible pour le moment.</div>
      ) : loading ? (
        <div style={{ color: 'var(--text-muted)', fontSize: '0.85rem' }}>Chargement de l&apos;historique...</div>
      ) : detail ? (
        <>
          <div className="grid-4" style={{ gap: 10, marginBottom: 18 }}>
            {[
              ['Séances', detail.sessions],
              ['Meilleure charge', detail.bestWeight > 0 ? `${detail.bestWeight} kg` : 'Poids du corps'],
              ['Meilleures répétitions', detail.bestReps],
              ['Volume total', detail.totalVolume > 0 ? `${Math.round(detail.totalVolume).toLocaleString('fr-FR')} kg` : '—'],
            ].map(([label, value]) => (
              <div key={String(label)} className="stat-card">
                <div className="stat-label">{label}</div>
                <div style={{ fontWeight: 800, marginTop: 4, fontSize: '1rem' }}>{value}</div>
              </div>
            ))}
          </div>
          <div style={{ overflowX: 'auto' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.82rem' }}>
              <thead>
                <tr style={{ color: 'var(--text-muted)', textAlign: 'left', borderBottom: '1px solid var(--border)' }}>
                  <th style={{ padding: '9px 8px' }}>Séance</th>
                  <th style={{ padding: '9px 8px' }}>Séries</th>
                  <th style={{ padding: '9px 8px' }}>Répétitions</th>
                  <th style={{ padding: '9px 8px' }}>Charge max</th>
                  <th style={{ padding: '9px 8px', textAlign: 'right' }}>Volume</th>
                </tr>
              </thead>
              <tbody>
                {detail.points.slice().reverse().map(point => (
                  <tr key={point.date} style={{ borderBottom: '1px solid var(--border)' }}>
                    <td style={{ padding: '11px 8px', fontWeight: 600 }}>{point.date}</td>
                    <td style={{ padding: '11px 8px' }}>{point.sets}</td>
                    <td style={{ padding: '11px 8px' }}>{point.reps || '—'}</td>
                    <td style={{ padding: '11px 8px' }}>{point.bestWeight > 0 ? `${point.bestWeight} kg` : 'Poids du corps'}</td>
                    <td style={{ padding: '11px 8px', textAlign: 'right', color: 'var(--primary)', fontWeight: 700 }}>
                      {point.volume > 0 ? `${Math.round(point.volume).toLocaleString('fr-FR')} kg` : '—'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      ) : (
        <div style={{ color: '#ef4444', fontSize: '0.85rem' }}>L&apos;historique est indisponible.</div>
      )}
    </div>
  );
}
