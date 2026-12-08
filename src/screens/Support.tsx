import { useState, useEffect } from 'react';
import { request } from '../lib/live';
import { useTask, dateTime } from '../lib/workflow';
const faq = [
  ['What if I need emergency assistance?', 'For immediate danger, call 112 directly. In Uttar Pradesh, Jansunwai is the official grievance portal. TRIVENI complements these services.', 'home','Emergency assistance'],
  ['How can I switch languages or listen to updates?', 'Choose Hindi or English in the header. Reports can also be written in Hinglish, Awadhi or Bhojpuri. Open a receipt and choose Listen to summary. If a voice is unavailable, read the transcript.', 'history','Listen to my complaint'],
  [
    'How do I report a problem?',
    'Open Report an Issue, describe what happened in your language and give the location. You can type, dictate or attach a photo. Keep your private receipt.',
    'report',
    'Report an Issue',
  ],
  [
    'How does AI assess a complaint?',
    'Safety rules look for urgent indicators first. The assessment records supporting evidence, missing details and whether limited fallback rules were used. An officer can correct the recommendation.',
    'history',
    'Read my assessment',
  ],
  [
    'How is my department assigned?',
    'The service checks the issue category and jurisdiction against the local directory. Uncertain cases enter officer review. The complaint timeline records transfers and assignments.',
    'history',
    'View assignment',
  ],
  [
    'Where can I track or reopen my complaint?',
    'Open your saved receipt in My Complaints. Review the repair evidence and choose Problem persists to dispute a repair. For an unresolved case, contact its department through Messages or call 1076.',
    'history',
    'Open My Complaints',
  ],
  [
    'How can I contact the department privately?',
    'Choose your complaint in Messages, then Private Complaint Conversation. You can send text, an evidence photo or a voice reply. Official updates and moderated community observations have separate tabs.',
    'messages',
    'Open Messages',
  ],
  [
    'How does Jan Samman work?',
    'Points depend on reviewed contributions to verified repairs. Rankings show eligible participants. Publishing your chosen display name requires consent in My Profile.',
    'samman',
    'View Jan Samman',
  ],
  [
    'Can I call, use WhatsApp or send audio?',
    'Use the microphone in Report an Issue, or attach an audio reply to a private message. JanVaani shows available phone and WhatsApp options and labels its channel exercise. For official grievance assistance call 1076.',
    'janvaani',
    'Calling and audio options',
  ],
  [
    'What if a submission or microphone fails?',
    'Check connectivity and browser microphone permission. Retry with the existing receipt to keep the same case ID. You can also type or upload a short audio clip.',
    'history',
    'Recover a receipt',
  ],
  [
    'Who can see my details?',
    'Keep the receipt private. Access to complaint conversations is limited to the owner and authorized staff. Supervisors review community text before sharing it. Human review is available for uncertain AI decisions.',
    'profile',
    'Privacy and account settings',
  ],
];
export default function Support() {
  const [q, setQ] = useState(''),
    [category, setCategory] = useState('Reporting'),
    [note, setNote] = useState(''),
    [id, setId] = useState(''),
    task = useTask();
  const items = faq.filter((v) => v.slice(0, 2).join(' ').toLowerCase().includes(q.trim().toLowerCase()));
  return (
    <section className="citizen-page workspace-page">
      <h1>Help and Support</h1>
      <div className="support-options">
        <article className="service-card">
          <h2>Existing complaint</h2>
          <p>Check the timeline, message the assigned desk or review a repair.</p>
          <a href="#history">Open My Complaints →</a>
        </article>
        <article className="service-card">
          <h2>Official grievance assistance</h2>
          <a href="tel:1076">Call 1076</a>
          <a href="https://jansunwai.up.nic.in/">Jansunwai portal</a>
        </article>
        <article className="service-card">
          <h2>Emergency assistance</h2>
          <p>Immediate danger? Contact the official emergency service directly.</p>
          <a href="tel:112">Call 112</a>
        </article>
        <details className="service-card">
          <summary>Report a technical problem</summary>
          <p>Describe the app error. Omit names, contact details, case receipts and passwords.</p>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void task.run(async () => {
                const r = await request<{ id: string }>(
                  '/support/technical',
                  {},
                  { component: category, description: note },
                );
                setId(r.id);
                setNote('');
              });
            }}
          >
            <label>
              App area
              <select
                className="field"
                value={category}
                onChange={(e) => {
                  setCategory(e.target.value);
                  setId('');
                }}
              >
                {['Reporting', 'Tracking', 'Map', 'Messages', 'Account', 'Accessibility', 'Other'].map(
                  (c) => (
                    <option key={c}>{c}</option>
                  ),
                )}
              </select>
            </label>
            <label>
              What went wrong?
              <textarea
                required
                minLength={10}
                maxLength={600}
                className="field"
                value={note}
                onChange={(e) => {
                  setNote(e.target.value);
                  setId('');
                }}
              />
            </label>
            <button className="primary-link" disabled={task.busy}>
              Send technical report
            </button>
            {id && <p role="status">Technical report saved · {id}</p>}
            {task.error && <p role="alert">{task.error}</p>}
          </form>
        </details>
      </div>
      <section className="service-card">
        <h2>Frequently asked questions</h2>
        <label>
          Search help
          <input className="field" type="search" value={q} onChange={(e) => setQ(e.target.value)} />
        </label>
        {items.map(([title, answer, link, label]) => (
          <details key={title}>
            <summary>{title}</summary>
            <p>{answer}</p>
            <a href={'#' + link}>{label} →</a>
          </details>
        ))}
        {!items.length && <p>No matching questions. Try “receipt”, “routing” or “audio”.</p>}
      </section>
    </section>
  );
}
export function TechnicalReports({ token }: { token: string }) {
  const [items, setItems] = useState<
      { id: string; created: number; component: string; description: string }[] | null
    >(null),
    task = useTask();
  const load = () =>
    task.run(async () =>
      setItems(await request('/officer/technical-reports', { Authorization: 'Bearer ' + token })),
    );
  useEffect(() => {
    void load();
  }, [token]);
  return (
    <section className="service-card">
      <h2>Technical problem reports</h2>
      <button disabled={task.busy} onClick={load}>
        Refresh technical reports
      </button>
      {task.error ? (
        <p role="alert">{task.error}</p>
      ) : items === null ? (
        <p>Loading reports…</p>
      ) : !items.length ? (
        <p>No technical reports received.</p>
      ) : (
        items.map((r) => (
          <details key={r.id}>
            <summary>
              {r.component} · {dateTime(r.created)}
            </summary>
            <p>{r.description}</p>
            <small>{r.id}</small>
          </details>
        ))
      )}
    </section>
  );
}
