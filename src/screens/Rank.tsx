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
  const [data, setData] = useState<Profile | null>(null),
    [error, setError] = useState('');
  useEffect(() => {
    let active = true;
    request<Profile>('/citizen/contributions', { Authorization: 'Bearer ' + token })
      .then((d) => {
        if (active) {
          setData(d);
          setError('');
        }
      })
      .catch(() => {
        if (active) setError('Private standings unavailable.');
      });
    return () => {
      active = false;
    };
  }, [token, version, attempt]);
  return (
    <section className="service-card">
      <h3>My Jan Samman</h3>
      {error ? (
        <p role="alert">
          {error} <button onClick={() => bump((v) => v + 1)}>Retry</button>
        </p>
      ) : data ? (
        <>
          <p>
            {data.points} recognition points · {data.verified_reports} verified reports · {data.contributions}{' '}
            verified contributions · {data.resolved_incidents} incidents helped resolve
          </p>
          <div className="quality-summary">
            <strong>
              {data.quality.score === null
                ? 'Awaiting a reviewed civic contribution'
                : data.quality.score + ' / 100'}
            </strong>
            <span>Contribution quality · {data.quality.level || 'Awaiting review'}</span>
          </div>
          <p>
            State rank · {data.quality.rank ?? 'Awaiting eligibility'} · {data.quality.eligible} eligible
            participants
          </p>
          {!Object.keys(data.quality.districts).length && <p>District rank · Awaiting a reviewed contribution with a verified district.</p>}
          {Object.entries(data.quality.districts).map(([name, r]) => (
            <p key={name}>
              {name} · Rank {r.rank ?? 'Awaiting eligibility'} · {r.eligible} eligible
            </p>
          ))}
          <p>
            {data.quality.count} distinct reviewed incidents · {data.quality.minimum} required for a quality
            rank.{' '}
            {data.quality.next
              ? 'Next level · ' + data.quality.next.label + ' at ' + data.quality.next.score + '/100.'
              : ''}
          </p>
          {data.quality.next && data.quality.score !== null && (
            <progress
              aria-label="Progress toward next recognition level"
              value={data.quality.score}
              max={data.quality.next.score}
            />
          )}
          <p>Achievements · {data.badges.join(', ') || 'None yet'}</p>
          {!compact && (
            <details>
              <summary>Quality score breakdown</summary>
              {Object.entries(data.quality.weights).map(([k, v]) => (
                <p key={k}>
                  {human(k)} · {v}% weight · {data.quality.breakdown[k] ?? 'Awaiting evidence'}
                </p>
              ))}
              <p>
                This demonstration policy uses reviewer assessments of verified civic outcomes on a 0–4 scale.
                Each distinct incident carries equal weight. Request a correction in your private complaint
                conversation.
              </p>
              {data.quality.reviews.map((r) => (
                <p key={r.case_id + r.cycle}>
                  <a href={'#messages/' + r.case_id}>
                    {dateTime(r.reviewed)} · Repair {r.cycle}
                  </a>{' '}
                  · {r.reason}
                </p>
              ))}
            </details>
          )}
          {compact ? (
            <a href="#samman">View contribution history</a>
          ) : (
            <details>
              <summary>Contribution history ({data.history.length})</summary>
              <p>
                {Object.entries(data.policy)
                  .map(([kind, points]) => human(kind) + ' · ' + points + ' points')
                  .join(' / ')}
              </p>
              {data.history.map((h) => (
                <p key={h.case_id + h.kind}>
                  {dateTime(h.at)} · {h.case_id} · {human(h.kind)} · +{h.points}
                </p>
              ))}
            </details>
          )}
        </>
      ) : (
        <p>Loading private standings…</p>
      )}
    </section>
  );
}
