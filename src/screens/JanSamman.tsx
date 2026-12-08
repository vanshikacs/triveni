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
      <h1>Jan Samman — Your Contribution. Your Recognition.</h1>
      <p>
        Every useful report helps improve Uttar Pradesh. Earn recognition through verified civic contributions
        and responsible participation.
      </p>
      <nav className="context-tabs" aria-label="Recognition sections">
        {[
          ['contributions', 'My Contributions'],
          ['citizens', 'Citizen Leaderboard'],
          ['departments', 'Department Leaderboard'],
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
  const [month, setMonth] = useState(''),
    [quarter, setQuarter] = useState(''),
    [query, setQuery] = useState('');
  const token = sessionStorage.getItem('triveni-citizen-session');

  const [district, setDistrict] = useState(''),
    [data, setData] = useState<{
      eligible: number;
      mine: { rank: number | null; count: number } | null;
      minimum: number;
      rows: { rank: number; name: string; score: number; count: number; level: string; mine: boolean }[];
      districts: string[];
    } | null>(null),
    [version, bump] = useState(0),
    [error, setError] = useState('');
  useEffect(() => {
    let live = true;
    setData(null);
    setError('');
    request<NonNullable<typeof data>>(
      '/citizen/rankings?' +
        new URLSearchParams({ basis: 'quality', district_filter: district, month, quarter }),
      token ? { Authorization: 'Bearer ' + token } : {},
    )
      .then((v) => {
        if (live) setData(v);
      })
      .catch((e) => {
        if (live) setError(String(e));
      });
    return () => {
      live = false;
    };
  }, [district, month, quarter, token, version]);
  return (
    <section className="service-card">
      <h2>Citizen Leaderboard</h2>
      <div className="form-grid">
        <label>
          Month
          <input
            className="field"
            type="month"
            value={month}
            onChange={(e) => {
              setMonth(e.target.value);
              setQuarter('');
            }}
          />
        </label>
        <label>
          Quarter
          <select
            className="field"
            value={quarter}
            onChange={(e) => {
              setQuarter(e.target.value);
              setMonth('');
            }}
          >
            <option value="">All periods</option>
            {Array.from({ length: 20 }, (_, i) => {
              const q = new Date().getFullYear() - Math.floor(i / 4) + '-Q' + (4 - (i % 4));
              return <option key={q}>{q}</option>;
            })}
          </select>
        </label>
      </div>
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
          <p>
            Your rank · {data.mine?.rank ?? 'Awaiting eligibility'}. At least {data.minimum} independently
            reviewed civic outcomes are required. Rankings use average quality across distinct incidents.
          </p>
          {data.rows.length ? (
            <>
              <div className="recognition-podium">
                {data.rows
                  .filter((r) => r.rank <= 3)
                  .slice(0, 3)
                  .map((r, i) => (
                    <article key={i}>
                      <small>RANK {r.rank}</small>
                      <strong>{r.name}</strong>
                      <span>
                        {r.level} · {r.score}/100
                      </span>
                    </article>
                  ))}
              </div>
              <label>
                Search public contributors
                <input
                  className="field"
                  type="search"
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                />
              </label>
              <div className="score-table">
                <table>
                  <thead>
                    <tr>
                      {['Rank', 'Citizen', 'Recognition level', 'Score', 'Reviewed incidents'].map((h) => (
                        <th key={h}>{h}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {data.rows
                      .filter((r) => r.name.toLocaleLowerCase().includes(query.trim().toLocaleLowerCase()))
                      .map((r, i) => (
                        <tr className={r.mine ? 'mine' : ''} key={i}>
                          <td>{r.rank}</td>
                          <td>
                            {r.name}
                            {r.mine ? ' · You' : ''}
                          </td>
                          <td>{r.level}</td>
                          <td>{r.score}</td>
                          <td>{r.count}</td>
                        </tr>
                      ))}
                  </tbody>
                </table>
              </div>
              {!data.rows.some((r) =>
                r.name.toLocaleLowerCase().includes(query.trim().toLocaleLowerCase()),
              ) && <p>No matching public names.</p>}
            </>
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
