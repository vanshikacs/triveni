import { Medal, MessagesSquare, ShieldCheck, Trophy } from 'lucide-react';
import { useEffect, useState } from 'react';
import { request } from '../lib/live';
import { dateTime, human } from '../lib/workflow';
type Rank = { rank: number | null; eligible: number };
type Quality = {
  reviews: { case_id: string; cycle: number; reviewed: number; reason: string }[];
  eligible: number;
  minimum: number;
  score: number | null;
  count: number;
  rank: number | null;
  level: string | null;
  next: { label: string; score: number } | null;
  weights: Record<string, number>;
  breakdown: Record<string, number>;
  districts: Record<string, Rank>;
};
type Profile = {
  quality: Quality;
  points: number;
  contributions: number;
  verified_reports: number;
  resolved_incidents: number;
  history: { case_id: string; points: number; kind: string; at: number }[];
  state: Rank;
  districts: Record<string, Rank>;
  policy: Record<string, number>;
  badges: string[];
};
export default function RecognitionRank({
  token,
  version,
  compact = false,
}: {
  token: string;
  version?: string;
  compact?: boolean;
}) {
  const [attempt, bump] = useState(0);
  useRecordRefresh(bump);
  const [data, setData] = useState<Profile | null>(null),
    [error, setError] = useState('');
  useEffect(() => {
    if (!token) {
      setData(null);
      setError('');
      return;
    }
    let valid = true;
    request<Profile>('/citizen/contributions', { Authorization: 'Bearer ' + token })
      .then((d) => {
        if (valid) {
          setData(d);
          setError('');
        }
      })
      .catch(() => {
        if (valid) setError('Private standings unavailable.');
      });
    return () => {
      valid = false;
    };
  }, [token, version, attempt]);
  const q = data?.quality,
    district = Object.entries(q?.districts || {}).sort(([a], [b]) => a.localeCompare(b))[0];
  const next = q?.next,
    score = q?.score,
    achieved = data?.history || [];
  if (compact)
    return (
      <section className="service-card">
        <h3>My Jan Samman</h3>
        <p>
          {score ?? '—'}/100 civic score · {(data?.points ?? 0).toLocaleString()} recognition points
        </p>
        <a href="#samman">View recognition and contributions</a>
      </section>
    );
  return (
    <article className="honour-card">
      <header className="honour-title">
        <span className="trophy-seal">
          <Trophy size={34} />
        </span>
        <div>
          <h1>Jan Samman</h1>
          <p>Good citizenship deserves recognition.</p>
          <span className="achievement-level">{q?.level || 'Awaiting verified contributions'}</span>
        </div>
      </header>
      {error && (
        <p role="alert">
          {error} <button onClick={() => bump((i) => i + 1)}>Retry</button>
        </p>
      )}
      <div className="honour-kpis">
        {[
          ['Civic score', score == null ? '—' : score + '/100'],
          ['Recognition points', data ? data.points.toLocaleString() : '—'],
          ['District rank', district?.[1].rank ? '#' + district[1].rank : '—'],
          ['State rank', q?.rank ? '#' + q.rank : '—'],
        ].map(([k, v]) => (
          <div key={k}>
            <span>{k}</span>
            <strong>{v}</strong>
          </div>
        ))}
      </div>
      <section className="honour-progress">
        <h2>
          {next
            ? 'Progress towards ' + next.label
            : q?.level
              ? 'Highest recognition level'
              : 'Your first recognition'}
        </h2>
        <progress aria-label="Recognition level progress" max={next?.score || 100} value={score || 0} />
        <p>
          {next && score != null
            ? Math.max(0, Math.ceil((next.score - score) * 10) / 10) + ' more civic-score points required'
            : q?.level
              ? 'All quality thresholds reached.'
              : 'A reviewed civic contribution starts your progress.'}
        </p>
      </section>
      <h2>Your achievements</h2>
      <div className="achievement-grid">
        {[
          { icon: ShieldCheck, label: 'Verified reporter', earned: !!data?.verified_reports },
          {
            icon: MessagesSquare,
            label: 'Helpful contributor',
            earned: achieved.some((e) => e.kind === 'reviewed_evidence'),
          },
          { icon: Medal, label: 'Repair confirmed', earned: !!data?.resolved_incidents },
        ].map(({ icon: Icon, label, earned }) => (
          <div key={label} className={earned ? 'earned' : ''}>
            <Icon size={23} />
            <strong>{label}</strong>
            <small>{earned ? 'Earned' : 'To earn'}</small>
          </div>
        ))}
      </div>
      {!token && (
        <p>
          <a href="#profile">Sign in and link your receipts</a> to see your private standing.
        </p>
      )}
      {token && !data && !error && <p role="status">Loading your contributions…</p>}
      <details>
        <summary>How recognition works</summary>
        <p>
          Two distinct, independently reviewed civic outcomes qualify for a rank. Average quality determines
          ranking. Recognition points accumulate separately. Only consented names appear publicly.
        </p>
        {q && (
          <>
            <p>
              {q.count} reviewed incidents · {q.eligible} eligible statewide · {data?.points} recognition
              points
            </p>
            {Object.entries(q.weights).map(([k, v]) => (
              <p key={k}>
                {human(k)} · {v}% weight · {q.breakdown[k] ?? 'Awaiting evidence'}
              </p>
            ))}
            {Object.entries(q.districts).map(([name, r]) => (
              <p key={name}>
                {name} · {r.rank ? '#' + r.rank : 'Awaiting eligibility'} of {r.eligible} eligible
              </p>
            ))}
          </>
        )}
      </details>
      {data && (
        <details>
          <summary>Contribution history ({achieved.length})</summary>
          {achieved.slice(0, 50).map((h) => (
            <p key={h.case_id + h.kind}>
              {dateTime(h.at)} · <a href={'#history/' + h.case_id}>{human(h.kind)}</a> · +{h.points}
            </p>
          ))}
          {q?.reviews.map((r) => (
            <p key={r.case_id + r.cycle}>
              {dateTime(r.reviewed)} · <a href={'#messages/' + r.case_id}>Review and corrections</a> ·{' '}
              {r.reason}
            </p>
          ))}
        </details>
      )}
    </article>
  );
}
import {useRecordRefresh} from '../lib/live';
