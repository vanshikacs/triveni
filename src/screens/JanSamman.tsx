import { useEffect, useState } from 'react';
import { headersFor, pathFor, receipts, request } from '../lib/live';
import { useTask, type Detail } from '../lib/workflow';
import { Button } from '../components/ui';
import RecognitionRank from './Rank';
import Performance from './Performance';

function Contributions() {
  const items = receipts(),
    token = sessionStorage.getItem('triveni-citizen-session'),
    task = useTask();
  const [honours, setHonours] = useState<Record<string, number> | null>(null);
  const [contributions, setContributions] = useState<{ id: string; points: number }[] | null>(null);
  const loadCounts = () => task.run(async () => setHonours(await request('/recognition', {})));
  useEffect(() => {
    void loadCounts();
  }, []);
  async function contributionsInWallet() {
    const verified = [];
    for (const ticket of items) {
      const d = await request<Detail>(pathFor(ticket) + '/timeline', headersFor(ticket));
      const points =
        d.work.status === 'verified'
          ? (d.recognition?.points || 0) + (d.credits || []).reduce((n, c) => n + c.points, 0)
          : 0;
      if (points) verified.push({ id: d.case.id, points });
    }
    setContributions(verified);
  }
  return (
    <>
      {token ? (
        <RecognitionRank token={token} />
      ) : (
        <section className="service-card">
          <h2>My contributions</h2>
          <p>
            Sign in and link your receipts to see verified reports, points, achievements and private rankings
            across devices.
          </p>
          <a className="quiet-btn" href="#profile">
            My Profile
          </a>
        </section>
      )}
      <details className="service-card">
        <summary>How recognition works</summary>
        <p>
          A reviewed civic report and confirmed repair, helpful resolution feedback, or approved evidence can
          earn points. Credit is counted once per account, incident and activity. Reopened repairs become
          eligible again after verification. Only share information you already have from a safe place.
          Recognition is a prototype acknowledgement.
        </p>
      </details>
      {!!items.length && (
        <section className="panel p-4">
          <h2>My contribution history</h2>
          <Button disabled={task.busy} onClick={() => void task.run(contributionsInWallet)}>
            Check verified contributions
          </Button>
          {contributions && (
            <>
              <p>{contributions.length} verified contributions across the receipts in this tab</p>
              {contributions.map((c) => (
                <article key={c.id} className="recognition-certificate">
                  <h3>Jan Samman · Certificate of appreciation</h3>
                  <p>Verified contribution · {c.points} demonstration points</p>
                  <p className="break-all">{c.id}</p>
                  <small>TRIVENI prototype acknowledgement</small>
                </article>
              ))}
              {contributions.length > 0 && (
                <Button onClick={() => window.print()}>Print my appreciation certificates</Button>
              )}
            </>
          )}
        </section>
      )}
      <section className="service-card">
        <h2>Consented district contributions</h2>
        {honours === null ? (
          task.busy ? (
            <p>Checking public counts…</p>
          ) : null
        ) : Object.entries(honours).length ? (
          Object.entries(honours).map(([k, v]) => (
            <p key={k}>
              {k} · {v}
            </p>
          ))
        ) : (
          <p>No public contributions yet.</p>
        )}
      </section>
      {task.error && (
        <p role="alert">
          {task.error} <button onClick={loadCounts}>Refresh public counts</button>
        </p>
      )}
    </>
  );
}
export default function JanSamman({ section }: { section?: string }) {
  const tab = section === 'departments' || section === 'citizens' ? section : 'contributions';
  return (
    <section className="citizen-page workspace-page">
      <h1>Jan Samman — Civic Recognition and Accountability</h1>
      <p>
        Your verified contributions help improve your community. Earn recognition by reporting genuine issues
        and helping confirm their resolution.
      </p>
      <nav className="context-tabs" aria-label="Recognition sections">
        {[
          ['contributions', 'My Contributions'],
          ['citizens', 'Citizen Rankings'],
          ['departments', 'Department Rankings'],
        ].map(([id, label]) => (
          <a key={id} href={'#samman/' + id} aria-current={id === tab ? 'page' : undefined}>
            {label}
          </a>
        ))}
      </nav>
      {tab === 'departments' ? <Performance /> : tab === 'citizens' ? <CitizenRankings /> : <Contributions />}
    </section>
  );
}
function CitizenRankings() {
  const [district, setDistrict] = useState(''),
    [data, setData] = useState<{
      eligible: number;
      rows: { rank: number; name: string; points: number }[];
      districts: string[];
    } | null>(null),
    [version, bump] = useState(0),
    [error, setError] = useState('');
  useEffect(() => {
    let live = true;
    setData(null);
    setError('');
    request<NonNullable<typeof data>>('/citizen/rankings?district_filter=' + encodeURIComponent(district), {})
      .then((v) => {
        if (live) setData(v);
      })
      .catch((e) => {
        if (live) setError(String(e));
      });
    return () => {
      live = false;
    };
  }, [district, version]);
  return (
    <section className="service-card">
      <h2>Citizen Rankings</h2>
      <label>
        Ranking area
        <select className="field" value={district} onChange={(e) => setDistrict(e.target.value)}>
          <option value="">Statewide · Uttar Pradesh</option>
          {(data?.districts || [district].filter(Boolean)).map((d) => (
            <option key={d}>{d}</option>
          ))}
        </select>
      </label>
      {error ? (
        <p role="alert">
          {error} <button onClick={() => bump((n) => n + 1)}>Retry</button>
        </p>
      ) : data ? (
        <>
          <p>{data.eligible} eligible participants · Public names appear with account consent.</p>
          {data.rows.length ? (
            <ol>
              {data.rows.map((r, i) => (
                <li key={i}>
                  Rank {r.rank} · {r.name} · {r.points} points
                </li>
              ))}
            </ol>
          ) : (
            <p>No published rankings in this area yet.</p>
          )}
        </>
      ) : (
        <p>Loading rankings…</p>
      )}
      <a href="#profile">Manage ranking consent</a>
    </section>
  );
}
