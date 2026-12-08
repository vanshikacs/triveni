import { useEffect, useState } from 'react';
import { request } from '../lib/live';
import { human, useTask, type Verification } from '../lib/workflow';
import { departmentName } from '../lib/vera';
import OutcomeReviews from './OutcomeReviews';
import performance from '../../docs/product-engine-evaluation.json';
type Group = {
  area: string;
  category: string;
  incidents: number;
  case_id: string;
  department: string;
  evidence: string[]; reopened:number; hypothesis:string;
};
type Inspection = {
  id: string;
  department: string;
  reason: string;
  revision: number;
  state: string;
  findings: string;
  follow_up: string;
  recurrence_after_findings:number|null;
};
type Quarterly = {review_delays:Record<string,string[]>;period_incidents:number;current_backlog:number;disputed_repairs:number;seasonal_monthly_means:Record<string,number>; recurrence: Group[]; assignments: Inspection[] };
type Checks = {
  queue: { id: string; signals: string[]; state: string; safety: boolean; history: Verification[] }[];
  matrix: Record<string, number>;
  metrics: Record<string, number | null>;
};
export function VerificationForm({
  cid,
  headers,
  history,
  done,
  citizen = false,
}: {
  cid: string;
  headers: Record<string, string>;
  history: Verification[];
  done: () => Promise<void>;
  citizen?: boolean;
}) {
  const [state, setState] = useState('needs_verification'),
    [reason, setReason] = useState(''),
    task = useTask(),
    last = history.at(-1);
  return (
    <details>
      <summary>Report verification {last ? '· ' + human(last.state) : ''}</summary>
      {history.map((v) => (
        <p key={v.id}>
          <b>{human(v.state)}</b> · {v.reason}
        </p>
      ))}
      {(!citizen ||
        (last && ['needs_verification', 'confirmed_bogus', 'inconclusive'].includes(last.state))) && (
        <form
          className="space-y-2"
          onSubmit={(e) => {
            e.preventDefault();
            void task.run(async () => {
              await request('/cases/' + cid + '/verification', headers, {
                state: citizen ? 'appealed' : state,
                reason,
                previous: last?.id || 0,
              });
              setReason('');
              await done();
            });
          }}
        >
          {!citizen && (
            <label>
              Verification outcome
              <select className="field" value={state} onChange={(e) => setState(e.target.value)}>
                {['needs_verification', 'genuine', 'inconclusive', 'confirmed_bogus'].map((v) => (
                  <option key={v} value={v}>
                    {human(v)}
                  </option>
                ))}
              </select>
            </label>
          )}
          <label>
            {citizen ? 'Appeal reason' : 'Evidence and reason'}
            <textarea
              className="field"
              required
              minLength={5}
              maxLength={500}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
            />
          </label>
          <button disabled={task.busy} className="quiet-btn">
            {citizen ? 'Submit appeal' : 'Record review'}
          </button>
        </form>
      )}
      {task.error && <p role="alert">{task.error}</p>}
    </details>
  );
}
export default function Oversight({ token, view, initialQuarter }: { token: string; view: string; initialQuarter?:string }) {
  const now = new Date(),
    [quarter, setQuarter] = useState(initialQuarter && /^20\d\d-Q[1-4]$/.test(initialQuarter) ? initialQuarter : now.getUTCFullYear() + '-Q' + (1 + Math.floor(now.getUTCMonth() / 3)));
  const [data, setData] = useState<Quarterly | null>(null),
    [checks, setChecks] = useState<Checks | null>(null),
    [reason, setReason] = useState(''),
    [follow, setFollow] = useState('');
  const task = useTask(),
    h = { Authorization: 'Bearer ' + token };
  const load = async () => {
    if (view === 'evaluation') setChecks(await request('/officer/verification', h));
    else setData(await request('/officer/inspections?quarter=' + encodeURIComponent(quarter), h));
  };
  useEffect(() => {
    setData(null);
    setChecks(null);
    if (view === 'evaluation' || /^20\d\d-Q[1-4]$/.test(quarter)) void task.run(load);
  }, [token, view, quarter]); // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <div className="citizen-page space-y-4">
      <div className="eyeline">AI Governance · Drishti</div>
      <h1>{view === 'evaluation' ? 'AI evaluation & verification' : 'Quarterly inspection'}</h1>
      <a className="quiet-btn" href="#overview">
        ← Department overview
      </a>
      {view === 'evaluation' ? (
        <>
          <section className="panel p-5">
            <h2>Emergency safety evaluation</h2>
            {[performance.regression, performance.blind].map((d, i) => (
              <p key={i}>
                {i ? 'Previously held-out set' : 'Regression set'} · {d.deterministic.classification_correct}/
                {d.deterministic.cases} correctly classified · emergency recall{' '}
                {100 * d.deterministic.emergency_recall}%
              </p>
            ))}
          </section>
          <section className="panel p-5"><h2>Decision confusion matrices</h2>
          <p>True positives and true negatives are correct decisions. False positives raise a flag unnecessarily. False negatives miss a labelled issue. Precision measures how often a raised flag is correct. Recall measures how many labelled positives were found. F1 balances both. An em dash indicates an undefined rate.</p>
          {[performance.regression,performance.blind].map((d,i)=><details key={i}><summary>{i?'Previously held-out':'Regression'} · classification, routing, severity, emergency and links</summary>
          <p>{d.deterministic.route_candidates} department suggestions · {d.deterministic.route_abstentions} abstentions · {Math.round(100*d.deterministic.route_coverage)}% coverage</p>
          <div className="score-table"><table><thead><tr>{['Decision','TP','TN','FP','FN','Precision','Recall','F1'].map(k=><th key={k}>{k}</th>)}</tr></thead><tbody>{Object.entries(d.deterministic.matrices).map(([k,m])=>{const rate=d.deterministic.metrics[k as keyof typeof d.deterministic.metrics];return <tr key={k}><td>{k}</td>{[m.TP,m.TN,m.FP,m.FN,rate.precision,rate.recall,rate.f1].map((n,j)=><td key={j}>{n??'—'}</td>)}</tr>})}</tbody></table></div>
          <h3>Results by report language</h3>{Object.entries(d.deterministic.by_language).map(([l,v])=><p key={l}>{l} · {v.correct}/{v.cases} categories correct · {v.correct_routes}/{v.routed} suggestions correct · {v.abstentions} routing abstentions · emergency recall {v.emergency_metrics.recall??'—'}</p>)}</details>)}
          {Object.entries(performance.workflow_checks).map(([k,v])=><p key={k}>Synthetic {k==='integrity'?'integrity review flags':k} · {v.sample} observations · TP {v.matrix.TP}, TN {v.matrix.TN}, FP {v.matrix.FP}, FN {v.matrix.FN} · precision {v.metrics.precision??'—'}, recall {v.metrics.recall??'—'}, F1 {v.metrics.f1??'—'} · false-positive rate {v.metrics.false_positive_rate??'—'} · false-negative rate {v.metrics.false_negative_rate??'—'} · {v.sample}/{v.sample} screened. Integrity flags require human adjudication.</p>)}</section>
          <OutcomeReviews token={token}/>
          {checks && (
            <>
              <section className="panel p-5">
                <h2>Integrity confusion matrix</h2>
                <p>
                  Positive class · invalid after authorized review. Only adjudicated cases in your scope are
                  counted.
                </p>
                <div className="metric-grid">
                  {Object.entries(checks.matrix).map(([k, n]) => (
                    <article key={k}>
                      <strong>{n}</strong>
                      <span>
                        {
                          (
                            {
                              TP: 'True positive',
                              FP: 'False positive',
                              TN: 'True negative',
                              FN: 'False negative',
                            } as Record<string, string>
                          )[k]
                        }
                      </span>
                    </article>
                  ))}
                </div>
                <p>
                  {Object.entries(checks.metrics)
                    .map(
                      ([key, v]) =>
                        human(key) +
                        ' · ' +
                        (v === null ? 'insufficient labels' : (100 * v).toFixed(1) + '%'),
                    )
                    .join(' | ')}
                </p>
              </section>
              <section className="panel p-5">
                <h2>Verification queue</h2>
                {checks.queue.length ? (
                  checks.queue.map((r) => (
                    <article className="p-3" key={r.id}>
                      <a href={'#orchestrator/' + r.id}>{r.id} →</a>
                      <p>
                        {r.signals.join(' · ') || 'Human review'} · {human(r.state)}
                        {r.safety ? ' · Urgent safety review' : ''}
                      </p>
                      <VerificationForm headers={h} history={r.history} cid={r.id} done={load} />
                    </article>
                  ))
                ) : (
                  <p>No review referrals.</p>
                )}
              </section>
            </>
          )}
        </>
      ) : (
        <>
          <label>
            Quarter
            <input
              className="field"
              value={quarter}
              onChange={(e) => setQuarter(e.target.value)}
              pattern="20[0-9]{2}-Q[1-4]"
            />
          </label>
          <p>
            Recurring reports identify sites for inspection. Field evidence is required to confirm a physical
            cause.
          </p>
          {data && (
            <>
              <section className="panel p-5">
                <h2>Recurring issues</h2><button className="quiet-btn" onClick={()=>{
                  const quote=(v:unknown)=>'"'+String(v??'').replace(/^[=+@-]/,"'$&").replaceAll('"','""')+'"';
                  const rows=[['Quarter','Area','Category','Distinct incidents','Reopened','Suggested desk','Inspection hypothesis','Evidence references'],
                    ...data.recurrence.map(g=>[quarter,g.area,g.category,g.incidents,g.reopened,g.department,g.hypothesis,g.evidence.join(' ')])];
                  const blob=new Blob(['\ufeff'+rows.map(row=>row.map(quote).join(',')).join('\r\n')],{type:'text/csv;charset=utf-8'});
                  const url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download='TRIVENI-inspections-'+quarter+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
                }}>Download quarterly CSV</button><p>{data.period_incidents} incidents received · {data.current_backlog} still open · {data.disputed_repairs} disputed repairs.</p><p>Seasonal monthly averages · {Object.keys(data.seasonal_monthly_means).length?Object.entries(data.seasonal_monthly_means).map(([m,n])=>m+' · '+n).join(', '):'Insufficient multi-year coverage'}</p>
                {Object.entries(data.review_delays||{}).map(([desk,ids])=><details key={desk}><summary>{departmentName(desk)} · {ids.length} missed review deadlines</summary>{ids.map(id=><p key={id}><a href={'#orchestrator/'+id}>{id}</a></p>)}</details>)}
                {!data.recurrence.length && <p>No repeated incident group in this quarter.</p>}
                {data.recurrence.map((g) => (
                  <article key={g.case_id}>
                    <h3>
                      {g.area} · {g.category}
                    </h3>
                    <p>
                      Observed · {g.incidents} independent incidents · {g.reopened} reopened · {departmentName(g.department)}
                    </p>
                    <p>Inspection hypothesis · {g.hypothesis}</p>
                    <details>
                      <summary>Evidence references</summary>
                      {g.evidence.map((id) => (
                        <p key={id}>{id}</p>
                      ))}
                    </details>
                    <label>
                      Inspection objective
                      <textarea
                        className="field"
                        value={reason}
                        onChange={(e) => setReason(e.target.value)}
                      />
                    </label>
                    <button
                      className="quiet-btn"
                      disabled={task.busy || reason.length < 5}
                      onClick={() =>
                        void task.run(async () => {
                          await request('/officer/inspections', h, { case_id: g.case_id, quarter, reason });
                          setReason('');
                          await load();
                        })
                      }
                    >
                      Assign inspection
                    </button>
                  </article>
                ))}
              </section>
              <section className="panel p-5">
                <h2>Inspection assignments</h2>
                {!data.assignments.length && <p>No assignments yet.</p>}
                {data.assignments.map((v) => (
                  <article key={v.id}>
                    <h3>{departmentName(v.department)}</h3>
                    <p>
                      {v.reason} · {human(v.state)}
                    </p>
                    <p>
                      {v.findings} {v.follow_up} · Later incidents in the same category and area · {v.recurrence_after_findings??"Awaiting findings"}
                    </p>
                    <label>
                      Observed findings
                      <textarea
                        className="field"
                        value={reason}
                        onChange={(e) => setReason(e.target.value)}
                      />
                    </label>
                    <label>
                      Preventive follow-up
                      <input className="field" value={follow} onChange={(e) => setFollow(e.target.value)} />
                    </label>
                    <button
                      className="quiet-btn"
                      disabled={task.busy || reason.length < 5 || follow.length < 5}
                      onClick={() =>
                        void task.run(async () => {
                          await request('/officer/inspections/' + v.id, h, {
                            revision: v.revision,
                            findings: reason,
                            follow_up: follow,
                          });
                          setReason('');
                          setFollow('');
                          await load();
                        })
                      }
                    >
                      Save findings
                    </button>
                  </article>
                ))}
              </section>
            </>
          )}
        </>
      )}
      {task.error && <p role="alert">{task.error}</p>}
    </div>
  );
}
