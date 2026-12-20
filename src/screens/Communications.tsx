import StatusAudio, { stopSummaryAudio } from '../components/StatusAudio';
import { lazy, Suspense, useEffect, useRef, useState } from 'react';
import { api, request } from '../lib/live';
import { dateTime, human, useTask } from '../lib/workflow';

import { useInterface } from '../lib/interface';
import { useCaseDirectory } from '../lib/caseDirectory';
import { departmentName } from '../lib/vera';
import JanVaani, { AudioCapture } from './JanVaani';
import { readPhoto } from '../lib/workflow';
const Room = lazy(() => import('./RelayRoom'));
const labels = {
  official: 'Department Updates',
  community: 'Community Updates',
  private: 'Private Complaint Conversation',
  room: 'Voice and video',
};
type Tab = keyof typeof labels;
type Channel = Exclude<Tab, 'room'>;
type Message = {
  role: string;
  department: string | null;
  media?: string;
  mine?: boolean;
  id: number;
  at: number;
  source: string;
  kind: string;
  state: string;
  note: string;
  can_moderate: boolean;
};
type Thread = { channels: Record<Channel, Message[]>; unread: Record<Channel, number> };

function Media({ cid, m, headers }: { cid: string; m: Message; headers: Record<string, string> }) {
  const [url, setUrl] = useState(''),
    task = useTask();
  useEffect(
    () => () => {
      if (url) URL.revokeObjectURL(url);
    },
    [url],
  );
  async function open() {
    const r = await fetch(api + '/cases/' + cid + '/communications/' + m.id + '/media', {
      headers,
      cache: 'no-store',
      signal: AbortSignal.timeout(30000),
    });
    if (!r.ok) throw Error('Attachment unavailable.');
    setUrl(URL.createObjectURL(await r.blob()));
  }
  return (
    <div>
      {url ? (
        m.media?.startsWith('audio/') ? (
          <audio controls src={url} onPlay={e => {stopSummaryAudio(); document.querySelectorAll("audio,video").forEach(el => {if(el !== e.currentTarget) (el as HTMLMediaElement).pause();});}} />
        ) : (
          <img src={url} alt="Complaint evidence" className="max-h-72" />
        )
      ) : (
        <button className="quiet-btn" disabled={task.busy} onClick={() => void task.run(open)}>
          {task.error
            ? 'Retry attachment'
            : m.media?.startsWith('audio/')
              ? 'Play audio reply'
              : 'View attached photo'}
        </button>
      )}
      {task.error && <p role="alert">{task.error}</p>}
    </div>
  );
}
function Moderator({
  cid,
  message,
  headers,
  refresh,
}: {
  cid: string;
  message: Message;
  headers: Record<string, string>;
  refresh: () => void;
}) {
  const [text, setText] = useState(''),
    task = useTask();
  function review(decision: string) {
    void task.run(async () => {
      await request('/officer/cases/' + cid + '/community/' + message.id, headers, {
        decision,
        public_text: text,
      });
      refresh();
    });
  }
  return (
    <div>
      <label>
        Privacy-reviewed public version
        <textarea className="field" maxLength={800} value={text} onChange={(e) => setText(e.target.value)} />
      </label>
      <button disabled={task.busy || text.trim().length < 2} onClick={() => review('published')}>
        Publish reviewed text
      </button>{' '}
      <button disabled={task.busy} onClick={() => review('withheld')}>
        Withhold
      </button>
      {task.error && <p role="alert">{task.error}</p>}
    </div>
  );
}
export function Communications({
  cid,
  headers,
  supporting = false,
  initial = 'official',
  onRead,
}: {
  initial?: Tab;
  onRead?: (n: number) => void;
  cid: string;
  headers: Record<string, string>;
  supporting?: boolean;
}) {
  const [tab, setTab] = useState<Tab>(initial),
    [data, setData] = useState<Thread | null>(null),
    [note, setNote] = useState(''),
    [version, bump] = useState(0),
    [error, setError] = useState('');
  const [file, setFile] = useState<File | null>(null),
    [sent, setSent] = useState(false),
    [attachmentVersion, resetMedia] = useState(0);
  const attempt = useRef(''),
    onReadRef = useRef(onRead);
  useEffect(() => {
    onReadRef.current = onRead;
  }, [onRead]);
  function changeFile(f: File | null) {
    attempt.current = '';
    setFile(f);
    setSent(false);
  }
  const token = headers.Authorization || '',
    owner = headers['X-Case-Token'] || '',
    task = useTask();
  useEffect(() => {
    let live = true;
    const path = '/cases/' + cid + '/communications';
    const auth: Record<string, string> = token ? { Authorization: token } : { 'X-Case-Token': owner };
    async function load() {
      try {
        const v = await request<Thread>(path, auth);
        if (!live) return;
        if (tab !== 'room' && v.unread[tab] && document.visibilityState === 'visible') {
          const through = v.channels[tab].at(-1)?.id;
          if (through) {
            try {
              await request(path + '/read', auth, { channel: tab, through });
              v.unread[tab] = 0;
            } catch {
              /* Read-only roles retain their mailbox count. */
            }
          }
        }
        if (live) {
          setData(v);
          setError('');
          onReadRef.current?.(Object.values(v.unread).reduce((a, b) => a + b, 0));
        }
      } catch (e) {
        if (live) setError(String(e));
      }
    }
    void load();
    const timer = setInterval(load, 15000);
    window.addEventListener('triveni-record-updated',load);
    return () => {
      window.removeEventListener('triveni-record-updated',load);
      live = false;
      clearInterval(timer);
    };
  }, [cid, token, owner, tab, version]);
  const writable = tab === 'private' || (tab === 'official' && !!token) || (tab === 'community' && !token);
  async function send() {
    const clean = note.trim() || (file?.type.startsWith('audio/') ? 'Audio reply' : 'Photo evidence');
    const attachment = file ? { mime: file.type.split(';')[0], content: await readPhoto(file) } : undefined;
    attempt.current ||= crypto.randomUUID();
    await request('/cases/' + cid + '/communications', headers, {
      request_id: attempt.current,
      channel: tab,
      note: clean,
      attachment,
    });
    attempt.current = '';
    setNote('');
    setFile(null);
    resetMedia((n) => n + 1);
    setSent(true);
    bump((x) => x + 1);
  }
  return (
    <section className="v-panel space-y-3 thread">
      <h3>Incident conversation</h3>
      <nav className="v-tabs" aria-label="Communication channels">
        {(Object.keys(labels) as Tab[])
          .filter((k) => !supporting || k === 'official' || k === 'room')
          .map((k) => (
            <button
              key={k}
              disabled={task.busy}
              aria-pressed={tab === k}
              onClick={() => {
                setTab(k);
                setNote('');
                changeFile(null);
                resetMedia((n) => n + 1);
              }}
            >
              {labels[k]} {k !== 'room' && data?.unread[k] ? '(' + data.unread[k] + ')' : ''}
            </button>
          ))}
      </nav>
      {tab === 'room' ? (
        <Suspense fallback={<p>Loading room…</p>}>
          <Room cid={cid} headers={headers} />
        </Suspense>
      ) : (
        <>
          <p>
            {tab === 'official'
              ? 'Authorized department and case progress records.'
              : tab === 'community'
                ? 'Community observations reach linked reporters after a supervisor reviews the public text.'
                : 'Only this receipt owner and authorized case officers can read this conversation.'}
          </p>
          {!data && !error && <p role="status">Loading messages…</p>}
          {data && !data.channels[tab].length && <p>No messages in this channel.</p>}
          {data?.channels[tab].map((m) => (
            <article className="v-inset" key={m.id}>
              <small>
                {m.role}
                {m.department
                  ? ' · ' + departmentName(m.department)
                  : m.role === 'Authorized staff'
                    ? ' · ' + human(m.source)
                    : ''}{' '}
                · {dateTime(m.at)} ·{' '}
                {m.state === 'pending'
                  ? 'Awaiting moderation'
                  : m.state === 'published'
                    ? tab === 'community'
                      ? 'Privacy-reviewed observation'
                      : 'Department announcement'
                    : m.role === 'Citizen'
                      ? 'Citizen-reported'
                      : m.role === 'Authorized staff'
                        ? 'Staff-recorded'
                        : human(m.state)}{' '}
                · Saved
              </small>
              <p>{m.note}</p>
              {tab==="official"&&m.role==="Authorized staff"&&<StatusAudio cid={cid} headers={headers} messageId={m.id}/>}
              {m.media && <Media cid={cid} m={m} headers={headers} />}
              {m.can_moderate && (
                <Moderator cid={cid} headers={headers} message={m} refresh={() => bump((x) => x + 1)} />
              )}
            </article>
          ))}
          {writable && (
            <form
              onSubmit={(e) => {
                e.preventDefault();
                void task.run(send);
              }}
            >
              <label>
                Incident update
                <textarea
                  className="field"
                  disabled={task.busy}
                  required={!file}
                  minLength={2}
                  maxLength={800}
                  value={note}
                  onChange={(e) => {
                    attempt.current = '';
                    setSent(false);
                    setNote(e.target.value);
                  }}
                />
              </label>
              {tab === 'private' && (
                <details key={attachmentVersion}>
                  <summary>Add a photo or audio reply</summary>
                  <fieldset disabled={task.busy}>
                    <label>
                      Evidence photo
                      <input
                        type="file"
                        className="field"
                        accept="image/jpeg,image/png"
                        onChange={(e) => changeFile(e.target.files?.[0] || null)}
                      />
                    </label>
                    <AudioCapture
                      onText={setNote}
                      onAttach={(clip) => changeFile(new File([clip], 'Voice reply', { type: clip.type }))}
                    />
                  </fieldset>
                </details>
              )}
              {file && (
                <p>
                  Attached · {file.name}{' '}
                  <button type="button" onClick={() => changeFile(null)}>
                    Remove
                  </button>
                </p>
              )}
              <button className="primary-link" disabled={task.busy || (!file && note.trim().length < 2)}>
                {task.busy ? 'Sending…' : task.error ? 'Retry sending' : 'Post'}
              </button>
              {sent && <p role="status">Message saved.</p>}
            </form>
          )}
        </>
      )}
      {(error || task.error) && (
        <p role="alert">
          {error || task.error} <button onClick={() => bump((x) => x + 1)}>Refresh</button>
        </p>
      )}
    </section>
  );
}
export default function Messages({ chosen, room = false, gateway = false, jury = false }: { chosen?: string; room?: boolean; gateway?: boolean; jury?: boolean }) {
  const { staff, locale } = useInterface(),
    { rows, busy, error, retry } = useCaseDirectory(staff?.token);
  const [query, search] = useState(''),
    [counts, setCounts] = useState<Record<string, number>>({});
  const [previews,setPreviews]=useState<Record<string,{note:string;at:number}>>({});
  const [desktop, setDesktop] = useState(() => matchMedia('(min-width: 900px)').matches);
  useEffect(() => {
    const query = matchMedia('(min-width: 900px)'),
      change = () => setDesktop(query.matches);
    query.addEventListener('change', change);
    return () => query.removeEventListener('change', change);
  }, []);
  const linked = rows.filter((r) => r.incident === chosen);
  const selected =
    rows.find((r) => r.id === chosen) ||
    (linked.length === 1 ? linked[0] : !chosen && desktop ? rows[0] : undefined);
  const candidates = linked.length > 1 && !selected ? linked : rows;
  const matches = candidates.filter((r) =>
    [r.id, r.incident, r.title, departmentName(r.department),previews[r.id]?.note,r.workStatus||r.status]
      .join(' ')
      .toLowerCase()
      .includes(query.toLowerCase()),
  );
  useEffect(() => {
    let active = true;
    async function update() {
      for (const r of rows) {
        if (!active) return;
        try {
          const d = await request<Thread>('/cases/' + r.id + '/communications', r.headers);
          if (active) {
            const last=Object.values(d.channels).flat().sort((a,b)=>b.at-a.at || b.id-a.id)[0];
            if(last)setPreviews(p=>({...p,[r.id]:{note:last.note,at:last.at}}));
          }
          if (active)
            setCounts((p) => ({ ...p, [r.id]: Object.values(d.unread).reduce((a, b) => a + b, 0) }));
        } catch {
          /* Opening a conversation provides an actionable error. */
        }
      }
    }
    void update();
    const timer = setInterval(update, 60000);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, [rows]);
  return (
    <section className="citizen-page workspace-page">
      <h1>{staff?'Messages':locale==='hi'?'चैट / जनवाणी':'Chat / JanVaani'}</h1>
      {!staff&&<nav className="channel-mobile-tabs" aria-label="Communication workspace">
        <a aria-current={!gateway?'page':undefined} href={'#messages'+(chosen?'/'+chosen:'')}>Chat</a>
        <a aria-current={gateway?'page':undefined} href={'#janvaani'+(chosen?'/'+chosen:'')}>JanVaani</a>
      </nav>}
      <div className={staff?'staff-mail':('channel-layout '+(gateway?'show-gateway':'show-chat'))}><div className="channel-chat">
      {!staff&&<h2>Complaint conversations</h2>}
      {busy && <p role="status">Loading conversations…</p>}
      {error && (
        <p role="alert">
          {error} <button onClick={retry}>Retry</button>
        </p>
      )}
      <div className={'mailbox ' + (chosen && (!linked.length || selected) ? 'reading' : '')}>
        <aside className="mail-index">
          <label>
            Search conversations
            <input
              className="field"
              type="search"
              value={query}
              onChange={(e) => search(e.target.value)}
              placeholder="Complaint, incident or department"
            />
          </label>
          {linked.length > 1 && !selected && <p>Choose a receipt for this incident.</p>}
          {matches.map((r) => (
            <a
              key={r.id}
              aria-current={selected?.id === r.id ? 'page' : undefined}
              href={'#messages/' + r.id + (room ? '/room' : '')}
            >
              <strong>{human(r.title)}</strong>
              <small>{r.id.slice(0,3)+r.id.slice(-8)} · {departmentName(r.department)}</small>
              <small>{human(r.workStatus||r.status)}</small>
              {previews[r.id]&&<small className="chat-snippet">{previews[r.id].note} · {dateTime(previews[r.id].at)}</small>}
              {counts[r.id] > 0 && <b>{counts[r.id]} unread</b>}
            </a>
          ))}
          {!rows.length && !busy && !error && (
            <p>No accessible conversations. {!staff && <a href="#history">Open a private receipt</a>}</p>
          )}
          {candidates.length > 0 && query && !matches.length && <p>No matching conversations.</p>}
        </aside>
        <div className="mail-thread">
          <a className="mail-back quiet-btn" href="#messages">
            ← Conversations
          </a>
          {selected ? (
            <Communications
              key={selected.id + (room ? 'room' : '')}
              cid={selected.id}
              headers={selected.headers}
              initial={room ? 'room' : 'official'}
              supporting={selected.supporting}
              onRead={(n) => setCounts((p) => (p[selected.id] === n ? p : { ...p, [selected.id]: n }))}
            />
          ) : (
            <p>
              {chosen && !busy && !linked.length
                ? 'This conversation is unavailable with the current access.'
                : 'Select a conversation to read its updates.'}
            </p>
          )}
        </div>
        {selected && (
          <details
            className="mail-details"
            key={selected.id}

          >
            <summary>Incident details</summary>
            <strong>{human(selected.title)}</strong>
            <p>{human(selected.workStatus||selected.status)}</p>
            <p>{departmentName(selected.department)}</p>
            <p>{selected.priority || 'Severity awaiting review'}{selected.received ? ' · '+Math.max(0,Math.floor((Date.now()/1000-selected.received)/3600))+' hours since receipt' : ''}</p>
            <details><summary>Full references</summary><small>{selected.id}<br/>{selected.incident}</small></details>
            {!selected.supporting&&<StatusAudio cid={selected.id} headers={selected.headers}/>}
            {!selected.supporting && (
              <>
                <a href={(staff ? '#desk/' : '#history/') + selected.id}>Complaint timeline and evidence</a>
                <a href={(staff ? '#map/' : '#locations/') + (staff ? selected.incident : selected.id)}>
                  Incident Map
                </a>
              </>
            )}
          </details>
        )}
      </div></div>
      {!staff&&<JanVaani caseId={selected?.id} receipt={selected?.headers['X-Case-Token']} jury={jury}/>}</div>
    </section>
  );
}
