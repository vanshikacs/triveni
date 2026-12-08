import {useState} from 'react';
import { useCaseDirectory } from '../lib/caseDirectory';
import { departmentName } from '../lib/vera';
import { human } from '../lib/workflow';
import VeraMap from './VeraMap';
export default function Locations({ chosen }: { chosen?: string }) {
  const { rows, busy, error, retry } = useCaseDirectory(),
    r = rows.find((i) => i.id === chosen);
  const [history,showHistory]=useState(false);
  const visible=chosen?(r?[r]:[]):rows.filter(i=>history===['verified','rejected'].includes(i.status));
  const pins = Array.from(
    new Map(
      visible.map((i) => [
        i.incident,
        { incident_id: i.incident, pin: i.pin, category: i.title, priority: i.priority },
      ]),
    ).values(),
  );
  return (
    <section className="citizen-page workspace-page">
      <h1>Incident Map</h1>
      <p>Locations shared with your private receipts.</p>{!chosen&&<div className="context-tabs">{['Active incidents','Closed history'].map((v,i)=><button aria-pressed={history===!!i} key={v} onClick={()=>showHistory(!!i)}>{v}</button>)}</div>}
      {busy && <p role="status">Loading reported locations…</p>}
      {error && (
        <p role="alert">
          {error} <button onClick={retry}>Retry</button>
        </p>
      )}
      {rows.length > 0 && (
        <label>
          Complaint
          <select
            className="field"
            value={chosen || ''}
            onChange={(e) => (location.hash = '#locations' + (e.target.value ? '/' + e.target.value : ''))}
          >
            <option value="">All my complaints</option>
            {rows.map((i) => (
              <option value={i.id} key={i.id}>
                {human(i.title)} · {i.id}
              </option>
            ))}
          </select>
        </label>
      )}
      {!!visible.length && (
        <VeraMap
          ownerView
          rows={pins}
          selected={r?.incident || ''}
          onPick={(iid) => {
            const item = visible.find((i) => i.incident === iid);
            if (item) location.hash = '#locations/' + item.id;
          }}
        />
      )}
      {visible.map((i) => (
        <article key={i.id} className="service-card">
          <h2>{human(i.title)}</h2>
          <p>
            {i.location || 'No location supplied.'} ·{' '}
            {i.pin ? 'Reported coordinates available' : 'No reported pin'}
          </p>
          <p>
            {departmentName(i.department)} · {human(i.status)}
          </p>
          <a href={'#history/' + i.id}>{i.id} · Track complaint</a>
          <a href={'#messages/' + i.id}>Messages</a>
        </article>
      ))}
      {!busy && !visible.length && (
        <p>
          No accessible locations for this selection. <a href="#history">Open a private receipt</a>
        </p>
      )}
    </section>
  );
}
