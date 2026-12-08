import StatusAudio from '../components/StatusAudio';
import ReviewedSplit from './ReviewedSplit';
import ResponseServices from './ResponseServices';
import {Communications} from './Communications';
import { lazy, Suspense, useState } from 'react';
import {
  Activity,
  ArrowRight,
  Building2,
  CheckCircle2,
  Clock3,
  HeartPulse,
  MapPin,
  Mic,
  Radio,
  Send,
  ShieldCheck,
  Sparkles,
  Users,
  Video,
} from 'lucide-react';
import {
  age,
  band,
  category,
  departmentName,
  titleCase,
  type DemoEvent,
  type Facts,
  type Incident,
} from '../lib/vera';
import { dateTime, useTask } from '../lib/workflow';
import { request } from '../lib/live';
import { Assistance } from './Assistance';
import { VerificationForm } from './Oversight';
import { EvidenceForm } from './CaseHistory';
import { IncidentActions } from './Department';
import { Glyph, Panel, Risk, Triage, type LinkTo } from './VeraPanels';
const VeraMap = lazy(() => import('./VeraMap')),
  RelayRoom = lazy(() => import('./RelayRoom'));
type Props = {
  r: Incident;
  facts: Facts;
  rows: Incident[];
  link: LinkTo;
  token?: string;
  refresh: () => Promise<void>;
  record: (kind: string, note: string) => void;
  changes: DemoEvent[];
};
export function Timeline({ facts, showCaseLink = false }: { facts: Facts; showCaseLink?: boolean }) {
  const timeline = [
    ...facts.timeline.map((e) => ({
      key: 'e' + e.id,
      at: e.at,
      actor: e.actor,
      title: titleCase(e.kind),
      note: e.note,
    })),
    ...facts.audit.map((e) => ({
      key: 'a' + e.seq,
      at: e.at,
      actor: e.actor,
      title: titleCase(e.action),
      note: '',
    })),
  ].sort((a, b) => a.at - b.at);
  return (
    <Panel
      title="Operational incident timeline"
      icon={Clock3}
      aside={<>{showCaseLink && <a href={'#desk/' + facts.case.id}>{facts.case.id}</a>}<code>{timeline.length} recorded events</code></>}
    >
      <ol className="v-timeline event-stream">
        {timeline.map((e) => (
          <li key={e.key}>
            <div>
              <strong>{e.title}</strong>
              <span className="v-tag">{e.actor}</span>
              <time title={dateTime(e.at)}>{new Date(e.at * 1000).toLocaleTimeString()}</time>
            </div>
            {e.note && <p>{e.note}</p>}
          </li>
        ))}
      </ol>
      {!timeline.length && <p>Awaiting the first recorded event.</p>}
    </Panel>
  );
}
export function Intelligence({ r, facts }: { r: Incident; facts: Facts }) {
  const d = facts.case.current;
  const evidence = [...new Set([...(d?.evidence || []), ...facts.case.safety])];
  return (
    <Panel title="Incident intelligence" icon={Sparkles} aside={<Risk r={r} />}>
      <div className="v-facts four">
        {[
          ['Type', titleCase(category(r))],
          ['Severity', band(r)],
          ['AI confidence', r.uncertain ? 'Review needed' : 'Uncalibrated'],
          ['GPS accuracy', r.pin?.accuracy_m ? '±' + r.pin.accuracy_m + ' m' : 'Unverified'],
        ].map(([k, v]) => (
          <div key={k}>
            <small>{k}</small>
            <strong>{v}</strong>
          </div>
        ))}
      </div>
      <div className="v-facts">
        <div>
          <small>
            <Users size={14} />
            People affected
          </small>
          <p>{facts.credibility?.reported_people??facts.observations.people_affected_evidence[0] ?? 'Awaiting a verified count'}</p>
        </div>
        <div>
          <small>
            <HeartPulse size={14} />
            Possible injury
          </small>
          <p>{facts.observations.injury_observations[0] || 'Unconfirmed'}</p>
        </div>
      </div>
      {r.priority_score !== undefined && (
        <div className="v-inset">
          <small>Operational priority · demo policy</small>
          <strong>{r.priority_score}/100</strong>
          <p>{r.ranking_reasons?.join(' · ')}</p>
          <p>
            {r.review_due ? 'First review due ' + dateTime(r.review_due) : 'First-review target pending'} ·
            {r.first_review?'First review completed':r.review_remaining_minutes!=null?Math.abs(r.review_remaining_minutes)+' min '+(r.review_remaining_minutes<0?'overdue':'remaining'):''}. Report age · {r.age_minutes??0} min. Acknowledgement · {r.acknowledged_at?dateTime(r.acknowledged_at)+' ('+r.acknowledgement_minutes+' min after receipt)':'Pending'}.
          </p>
        </div>
      )}
      <div className="v-inset emphasis">
        <small>
          <Activity size={16} />
          Recommended action
        </small>
        <strong>
          {r.priority === 'P1'
            ? 'Immediate human safety review'
            : 'Review the evidence and confirm ownership'}
        </strong>
        {r.priority === 'P1' && <a href="tel:112">Immediate danger? Call 112 →</a>}
      </div>
      <div className="v-inset">
        <small>Why TRIVENI flagged this incident</small>
        {evidence.length ? (
          evidence.map((e) => (
            <p key={e}>
              <CheckCircle2 size={14} />
              {e}
            </p>
          ))
        ) : (
          <p>Assessment evidence pending.</p>
        )}
      </div>
    </Panel>
  );
}
export function Orchestrator(p: Props) {
  const { r, facts, link, token, refresh, record, changes } = p;
  const [tab, setTab] = useState(location.hash.endsWith('/brief') ? 'Voice triage' : 'Response plan');
  return (
    <>
      <div className="v-strip">
        <Glyph row={r} />
        <div>
          <strong>{r.summary}</strong>
          <small>
            <MapPin size={13} />
            {r.address || 'Location unverified'}
          </small>
        </div>
        <Risk r={r} />
      </div>
      <div className="v-tabs">
        {['Response plan', 'Voice triage', 'Live room'].map((s, i) => {
          const Icon = [Activity, Mic, Video][i];
          return (
            <button key={s} onClick={() => setTab(s)} aria-pressed={tab === s}>
              <Icon size={15} />
              {s}
            </button>
          );
        })}
      </div>
      {tab === 'Voice triage' ? (
        <>
          <Triage r={r} link={link} standalone />
          <Panel title="Incident briefing for human review" icon={Mic}>
            <p>
              <b>Case</b> · {r.cases[0]}
            </p>
            <p>
              <b>Situation</b> · {facts.case.current?.summary || facts.original_text}
            </p>
            <p>
              <b>Reported location</b> · {facts.location || 'Unverified'}
            </p>
            <p>
              <b>Department</b> · {departmentName(r.department)}
            </p>
            <p>
              <b>Evidence</b> · {(facts.case.current?.evidence || []).join(' · ') || 'Pending review'}
            </p>
            <p>
              <b>Clarification</b> ·{' '}
              {(facts.case.current?.missing_information || []).join(' · ') ||
                'Confirm conditions with the reporter'}
            </p>
            {token ? (
              <IncidentActions detail={facts} token={token} mode="brief" reload={refresh} />
            ) : (
              <button
                disabled={changes.some((e) => e.kind === 'brief_approved')}
                onClick={() => record('brief_approved', 'Reviewed exercise briefing')}
              >
                {changes.some((e) => e.kind === 'brief_approved')
                  ? 'Exercise brief approved'
                  : 'Approve exercise briefing'}
              </button>
            )}
          </Panel>
        </>
      ) : tab === 'Live room' ? (
        token?<a className="v-btn primary" href={link('rooms',r.cases[0])}>Open private voice and video consultation →</a>:<Room {...p} />
      ) : (
        <div className="v-columns">
          <div className="v-stack">
            <Intelligence r={r} facts={facts} />
            <Panel
              title="TRIVENI response orchestrator"
              icon={ShieldCheck}
              aside={<span className="v-tag">Human approval</span>}
            >
              <div className="v-facts">
                <div>
                  <small>Primary response</small>
                  <strong>{departmentName(r.department)}</strong>
                  <p>{titleCase(r.status)}</p>
                  <a href={link('map', r.incident_id)}>View incident map →</a>
                </div>
                <div>
                  <small>Supporting response</small>
                  <strong>
                    {facts.case.emergency_desks
                      ?.filter((x) => x !== r.department)
                      .map(departmentName)
                      .join(' · ') || (token ? 'Review assistance requests' : 'Exercise support desk')}
                  </strong>
                </div>
              </div>
              <div className="v-inset">
                <small>Operational directive</small>
                <p>Verify the report, record the responsible desk and request support where needed.</p>
              </div>
              {token ? (
                <><StatusAudio cid={r.cases[0]} headers={{Authorization:"Bearer "+token}} brief/>
                <Assistance cid={r.cases[0]} token={token} location={facts.case.location_id} /></>
              ) : (
                <div className="v-approvals">
                  {['Police patrol & traffic', 'Medical trauma & EMS', 'Municipal work order'].map((s) => (
                    <div key={s}>
                      <Building2 size={16} />
                      <strong>{s}</strong>
                      <button
                        disabled={changes.some((e) => e.note === s)}
                        onClick={() => record('exercise_approval', s)}
                      >
                        {changes.some((e) => e.note === s) ? 'Recorded' : 'Simulate approval'}
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </Panel>
            {token && (
              <div className="v-panel">
                {facts.parent_id ? <SplitReview cid={r.cases[0]} token={token} /> : !facts.case.safety.length && facts.work.status==='new' && <ReviewedSplit token={token} facts={facts} refresh={refresh}/>}
                <VerificationForm
                  cid={r.cases[0]}
                  headers={{ Authorization: 'Bearer ' + token }}
                  history={facts.verification || []}
                  done={refresh}
                />
              </div>
            )}
            {token && <IncidentActions detail={facts} token={token} reload={refresh} mode="orchestrator" />}
          </div>
          <div className="v-stack">
            <Panel title="Tactical multi-pin map" icon={MapPin}>
              <Suspense>
                <VeraMap
                  rows={[r]} caseId={token?r.cases[0]:undefined}
                  selected={r.incident_id}
                  onPick={(id) => (location.hash = link('orchestrator', id))}
                  token={token}
                />
              </Suspense>
            </Panel>
            {token&&<ResponseServices cid={r.cases[0]} token={token}/>}
            <Timeline facts={facts} />
          </div>
        </div>
      )}
    </>
  );
}
export function Feed({ r, facts, token, refresh, record }: Props) {
  const [filter, setFilter] = useState('All'),
    [message, setMessage] = useState(''),
    [attach, setAttach] = useState(false);
  const task = useTask();
  const events = facts.timeline.filter((e) =>
    /message|handover|progress|field_update|clarif|interpretation/.test(e.kind),
  );
  const actorGroup = (actor: string) =>
    actor === 'citizen'
      ? 'Citizens'
      : actor.includes('police')
        ? 'Police'
        : /health|medical/.test(actor)
          ? 'Hospital'
          : actor.includes('desk/')
            ? 'Department'
            : 'Staff';
  const visible = events.filter((e) => filter === 'All' || actorGroup(e.actor) === filter);
  const send = async () => {
    const note = message.trim();
    if (note.length < 3) return;
    if (token) {
      await request(
        '/officer/cases/' + r.cases[0] + '/action',
        { Authorization: 'Bearer ' + token },
        { action: 'message', revision: facts.work.revision, note },
      );
      await refresh();
    } else record('field_update', note);
    setMessage('');
  };
  return (
    <Panel title="Live incident updates" icon={Radio} aside={<span className="v-tag">Shared case feed</span>}>
      <div className="v-filter-line">
        {['All', 'Police', 'Hospital', 'Department', 'Citizens', 'Staff'].map((k) => (
          <button key={k} aria-pressed={filter === k} onClick={() => setFilter(k)}>
            {k} ({events.filter((e) => k === 'All' || actorGroup(e.actor) === k).length})
          </button>
        ))}
      </div>
      <div className="v-feed event-stream" aria-live="polite">
        {visible.length ? (
          visible.map((e) => (
            <article key={e.id}>
              <small>
                {e.actor} · {dateTime(e.at)}
              </small>
              <p>{e.note}</p>
              {e.translation && <p>{e.translation}</p>}
            </article>
          ))
        ) : (
          <div className="v-empty">
            <Radio />
            <strong>No field updates in this view yet.</strong>
            <small>Verified staff and citizen messages appear here.</small>
          </div>
        )}
      </div>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          void task.run(send);
        }}
      >
        <small>Posting as {token ? 'signed-in staff' : 'exercise coordinator'}</small>
        <div className="v-chips">
          {['Please confirm the location.', 'Is the route accessible?', 'Please share an update.'].map(
            (s) => (
              <button type="button" key={s} onClick={() => setMessage(s)}>
                {s}
              </button>
            ),
          )}
        </div>
        <div className="v-compose">
          <input
            aria-label="Incident update"
            value={message}
            maxLength={800}
            minLength={3}
            required
            onChange={(e) => setMessage(e.target.value)}
            placeholder="Type an incident update…"
          />
          <button className="primary" disabled={task.busy || message.trim().length < 3}>
            <Send size={15} />
            Post
          </button>
        </div>
      </form>
      {token && (
        <>
          <button onClick={() => setAttach(!attach)}>Attach evidence</button>
          {attach && (
            <EvidenceForm
              path={'/cases/' + r.cases[0]}
              headers={{ Authorization: 'Bearer ' + token }}
              done={refresh}
            />
          )}
        </>
      )}
      {task.error && <p role="alert">{task.error}</p>}
    </Panel>
  );
}
export function Updates(p: Props) {
  return (
    <div className="v-columns">
      {p.token?<Communications key={p.r.cases[0]} cid={p.r.cases[0]} headers={{Authorization:'Bearer '+p.token}}/>:<Feed {...p}/>}
      <div className="v-stack">
        <Panel title="Incident scene telemetry" icon={Activity} aside={<Risk r={p.r} />}>
          <h3>{titleCase(category(p.r))}</h3>
          <p>{p.r.summary}</p>
          <small>
            <MapPin size={13} />
            {p.r.address}
          </small>
        </Panel>
        <Panel title="Tactical perimeter view" icon={MapPin}>
          <Suspense>
            <VeraMap
              rows={[p.r]} caseId={p.token?p.r.cases[0]:undefined}
              selected={p.r.incident_id}
              token={p.token}
              onPick={(id) => (location.hash = p.link('updates', id))}
            />
          </Suspense>
        </Panel>
      </div>
    </div>
  );
}
export function MapView(p: Props) {
  const [tab, setTab] = useState('Intelligence & plan');
  return (
    <div className="v-map-layout">
      <Suspense>
        <VeraMap
          rows={p.rows}
          selected={p.r.incident_id}
          token={p.token}
          onPick={(id) => (location.hash = p.link('map', id))}
        />
      </Suspense>
      <aside className="v-stack">
        <div className="v-panel">
          <small>Incident · {p.r.incident_id}</small>
          <h2>{titleCase(category(p.r))}</h2>
          <p>{p.r.address}</p><p>Current action · {titleCase(p.r.status)}. Next step · {p.r.status==='awaiting_feedback'?'Citizen verification':p.r.status==='in_progress'?'Submit completion evidence':p.r.assignee?'Record department progress':'Confirm ownership and acknowledge'}.</p>
          <Risk r={p.r} />
          {p.token && (
            <p>
              <a href={'#fieldmap/' + p.r.cases[0]}>Open field position and resource controls →</a>
            </p>
          )}
        </div>
        <div className="v-tabs">
          {['Intelligence & plan', 'Live updates', 'Timeline'].map((s) => (
            <button key={s} aria-pressed={tab === s} onClick={() => setTab(s)}>
              {s}
            </button>
          ))}
        </div>
        {tab === 'Timeline' ? (
          <Timeline facts={p.facts} />
        ) : tab === 'Live updates' ? (
          p.token?<Communications key={p.r.cases[0]} cid={p.r.cases[0]} headers={{Authorization:'Bearer '+p.token}}/>:<Feed {...p}/>
        ) : (
          <>
            <Intelligence r={p.r} facts={p.facts} />
            {p.token&&<ResponseServices cid={p.r.cases[0]} token={p.token}/>}
            <Panel title="Assigned authorities & services" icon={Building2}>
              <a href={p.link('orchestrator', p.r.incident_id)}>{departmentName(p.r.department)} →</a>
            </Panel>
          </>
        )}
      </aside>
    </div>
  );
}
export function Room({ r, token, record, changes }: Props) {
  return (
    <Panel title={'Coordination room · ' + r.incident_id} icon={Video}>
      {token ? (
        <Suspense>
          <RelayRoom cid={r.cases[0]} headers={{ Authorization: 'Bearer ' + token }} />
        </Suspense>
      ) : (
        <>
          <p>Fictional room exercise · camera and microphone are off.</p>
          <button
            className="primary"
            disabled={changes.some((e) => e.kind === 'room_opened')}
            onClick={() => record('room_opened', 'Joined exercise room')}
          >
            {changes.some((e) => e.kind === 'room_opened') ? 'Joined exercise room' : 'Join exercise room'}
          </button>
        </>
      )}
    </Panel>
  );
}
export function Rooms({ rows, link }: { rows: Incident[]; link: LinkTo }) {
  const eligible = rows.filter((r) => r.priority === 'P1' || r.room_open);
  return (
    <div className="v-cards">
      {eligible.map((r) => (
        <article className="v-room" key={r.incident_id}>
          <header>
            <strong>{titleCase(category(r))}</strong>
            <span className="v-tag">{r.room_open ? 'Room open' : 'Standby'}</span>
            <code>{r.incident_id}</code>
          </header>
          <p>{r.summary}</p>
          <div className="v-inset">
            <small>
              <Users size={14} />
              Participants in channel
            </small>
            <strong>
              {r.members} authorized member{r.members !== 1 ? 's' : ''}
            </strong>
            {r.sampleScore && r.members > 0 && (
              <small>
                {['Exercise coordinator', 'Field responder', 'Desk officer'].slice(0, r.members).join(' · ')}
              </small>
            )}
          </div>
          <footer>
            <small>
              {band(r)} · {age(r.received)}
            </small>
            <a href={link('rooms', r.incident_id)} className="v-btn rose">
              <Video size={14} />
              {r.room_open ? 'Join live room' : 'Start session'}
              <ArrowRight size={14} />
            </a>
          </footer>
        </article>
      ))}
      {!eligible.length && (
        <div className="v-panel">
          No emergency rooms in this workspace. Select an incident above to start a consultation.
        </div>
      )}
    </div>
  );
}
function SplitReview({ cid, token }: { cid: string; token: string }) {
  const [reason, setReason] = useState(''),
    [saved, setSaved] = useState(false),
    task = useTask();
  return (
    <details>
      <summary>Correct ticket split · state reviewer</summary>
      <label>
        Reason
        <textarea className="field" value={reason} onChange={(e) => setReason(e.target.value)} />
      </label>
      <button
        disabled={task.busy || reason.trim().length < 5}
        onClick={() =>
          void task.run(async () => {
            await request(
              '/officer/tickets/' + cid + '/split',
              { Authorization: 'Bearer ' + token },
              { withdraw: !saved, reason },
            );
            setSaved(!saved);
          })
        }
      >
        {saved ? 'Restore ticket' : 'Withdraw mistaken child ticket'}
      </button>
      {task.error && <p role="alert">{task.error}</p>}
      {saved && <p>Withdrawal recorded.</p>}
    </details>
  );
}
