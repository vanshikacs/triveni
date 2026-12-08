import { useState, type ReactNode } from 'react';
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  Building2,
  CarFront,
  ChartNoAxesCombined,
  CheckCheck,
  ChevronRight,
  Clock3,
  FileText,
  Flame,
  HeartPulse,
  Layers,
  Lightbulb,
  MapPin,
  Mic,
  Radio,
  ShieldCheck,
  Siren,
  Sparkles,
  Timer,
  Video,
  Waves,
  type LucideIcon,
} from 'lucide-react';
import {
  age,
  band,
  category,
  compare,
  counts,
  departmentName,
  resolved,
  titleCase,
  type Incident,
  type Section,
} from '../lib/vera';
export type LinkTo = (section: Section, id?: string) => string;
export function Glyph({ row }: { row: Incident }) {
  const value = category(row).toLowerCase();
  const Icon = /fire|smoke/.test(value)
    ? Flame
    : /accident|road/.test(value)
      ? CarFront
      : /medic|health/.test(value)
        ? HeartPulse
        : /water/.test(value)
          ? Waves
          : /light|power/.test(value)
            ? Lightbulb
            : Siren;
  return (
    <span className={'v-glyph ' + Icon.displayName}>
      <Icon size={17} />
    </span>
  );
}
export function Panel({
  title,
  icon: Icon,
  aside,
  children,
  className = '',
}: {
  title: string;
  icon: LucideIcon;
  aside?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={'v-panel ' + className}>
      <header className="v-panel-head">
        <h2>
          <Icon size={17} />
          {title}
        </h2>
        {aside}
      </header>
      {children}
    </section>
  );
}
export function Metrics({ items }: { items: [string, string, string, LucideIcon][] }) {
  return (
    <div className="v-metrics metric-grid">
      {items.map(([label, value, hint, Icon]) => (
        <article key={label}>
          <div>
            {label}
            <span>
              <Icon size={17} />
            </span>
          </div>
          <strong>{value}</strong>
          <small>{hint}</small>
        </article>
      ))}
    </div>
  );
}
function Bars({ items, total }: { items: [string, number][]; total: number }) {
  return (
    <div className="v-bars">
      {items.length ? (
        items.map(([k, n]) => (
          <div key={k}>
            <div>
              <strong>{titleCase(k)}</strong>
              <code>
                {n} ({Math.round((100 * n) / total)}%)
              </code>
            </div>
            <progress value={n} max={total} aria-label={k} />
          </div>
        ))
      ) : (
        <p className="v-empty">No incidents in this selection.</p>
      )}
    </div>
  );
}
export function Risk({ r }: { r: Incident }) {
  return (
    <span className={'v-risk ' + r.priority}>
      <i />
      {band(r)}
      {r.priority_score || r.sampleScore ? ' · ' + (r.priority_score || r.sampleScore) + '/100' : ''}
    </span>
  );
}
export function Card({ r, link }: { r: Incident; link: LinkTo }) {
  return (
    <article className="v-incident queue-card">
      <header>
        <Glyph row={r} />
        <div>
          <strong>{titleCase(category(r))}</strong>
          <code>{r.incident_id}</code>
        </div>
        <Risk r={r} />
      </header>
      <p>{r.summary}</p>
      <small>
        <MapPin size={14} />
        {r.address || 'Location awaiting verification'}
      </small>
      <footer>
        <span className="v-tag">{titleCase(r.status)}</span>
        <small>
          <Clock3 size={12} />
          {age(r.received)}
        </small>
      </footer>
      <div className="v-actions">
        <a className="v-btn rose" href={link('rooms', r.incident_id)}>
          <Video size={14} />
          Live Room
        </a>
        <a className="v-btn primary" href={link('orchestrator', r.incident_id)}>
          Orchestrate <ChevronRight size={14} />
        </a>
      </div>
    </article>
  );
}
export const steps = [
  ['Capture', 'Voice or text input'],
  ['Detect', 'Language & hazard cues'],
  ['Clarify', 'Critical questions'],
  ['Summarize', 'Structured briefing'],
  ['Approve', 'Human authority action'],
];
export function Triage({
  r,
  link,
  standalone = false,
}: {
  r?: Incident;
  link: LinkTo;
  standalone?: boolean;
}) {
  const [step, setStep] = useState(0),
    [expanded, setExpanded] = useState(false);
  const hints = [
    r?.summary || 'Select an incident or submit a new report.',
    r ? band(r) + ' severity · ' + category(r) : 'Awaiting a report.',
    r?.uncertain
      ? 'Verify the uncertain observations with the reporter.'
      : 'Check the location, affected people and reported injuries.',
    r ? [r.summary, departmentName(r.department)].join(' · ') : 'A saved case is required.',
    'An authorized officer can review and approve the incident brief.',
  ];
  return (
    <section className="v-panel v-triage">
      <header className="v-panel-head">
        <div>
          <small>04 · VOICE TRIAGE</small>
          <h2>
            <Mic size={17} />
            AI Emergency Triage Channel
          </h2>
        </div>
        <span>Multilingual voice and text intake · officer-reviewed briefings</span>
      </header>
      <div className="v-steps">
        {steps.map(([label, sub], i) => (
          <button
            key={label}
            aria-pressed={step === i}
            onClick={() => {
              setStep(i);
              setExpanded(true);
            }}
          >
            <small>Step {i + 1}</small>
            <strong>
              {i + 1} · {label}
            </strong>
            <small>{sub}</small>
          </button>
        ))}
      </div>
      <div className="v-voice">
        <span className="v-voice-icon">
          <Mic size={21} />
        </span>
        <div>
          <strong>{expanded ? steps[step][0] : 'Emergency voice channel'}</strong>
          <p>{expanded ? hints[step] : r?.summary || 'Choose a case to prepare a briefing.'}</p>
        </div>
        {r &&
          (!standalone ? (
            <a className="v-btn primary" href={link('orchestrator', r.incident_id) + '/brief'}>
              Generate briefing <ArrowRight size={14} />
            </a>
          ) : (
            <button
              onClick={() => {
                setStep(3);
                setExpanded(true);
              }}
            >
              Generate briefing
            </button>
          ))}
      </div>
    </section>
  );
}
export function Overview({ rows, link, children, mapCaseId }: {
  rows: Incident[]; link: LinkTo; children?: ReactNode; mapCaseId?: string;
}) {
  const ordered = [...rows].sort(compare),
    reviews = rows.filter((r) => r.first_review !== null),
    active = rows.filter((r) => !resolved(r));
  const first = reviews.length
    ? (reviews.reduce((t, r) => t + (r.first_review! - r.received) / 60, 0) / reviews.length).toFixed(1) +
      ' min'
    : '—';
  const shortcuts: [Section, string, string, string, LucideIcon][] = [
    [
      'priority',
      'INCIDENTS',
      'Priority Incident Queue',
      active.length + ' active · Filter & review',
      AlertTriangle,
    ],
    ['orchestrator', 'COORDINATION', 'Response Orchestrator', 'Triage, routing & briefing', Radio],
    ['updates', 'MESSAGES', 'Incident conversations', 'Department and citizen updates', Activity],
    ['map', 'LOCATIONS', children ? 'Open full incident map' : 'Tactical Response Map', 'Locations & verified resources', MapPin],
  ];
  return (
    <>
      <Metrics
        items={[
          [
            'Critical emergency alerts',
            String(active.filter((r) => r.priority === 'P1').length),
            'Requires immediate review',
            AlertTriangle,
          ],
          [
            'Active response assignments',
            String(active.filter((r) => r.assignee).length),
            'Assigned to an internal team',
            Radio,
          ],
          ['Avg first response', first, 'Receipt to first staff review', Clock3],
          [
            'Awaiting verification',
            String(rows.filter((r) => r.uncertain).length),
            'Incidents flagged for human review',
            Sparkles,
          ],
        ]}
      />
      <div className="v-panel overview-outcomes"><strong>{active.filter(r=>r.status==='new').length} new cases</strong><strong>{active.filter(r=>r.status==='in_progress').length} in progress</strong><strong>{active.filter(r=>r.overdue&&!r.first_review).length} overdue first reviews</strong><span>Demonstration SLA</span><strong>{active.filter(r=>r.status==='reopened').length} reopened</strong><strong>{active.filter(r=>r.status==='clarification_required').length} awaiting clarification</strong><strong>{active.filter(r=>!r.first_review&&r.review_due&&r.review_due>Date.now()/1000&&r.review_due<Date.now()/1000+3600).length} due within one hour</strong><strong>{rows.filter(resolved).length} verified repairs</strong><a href={link('analytics')}>View performance →</a><a href={link('updates')}>Recent department updates →</a></div>
      <div className="v-shortcuts">
        {shortcuts.map(([key, num, title, hint, Icon]) => (
          <a key={key} href={link(key, key === 'map' && children ? mapCaseId : undefined)}>
            <span className="v-short-icon">
              <Icon size={18} />
            </span>
            <ChevronRight size={15} />
            <small>{num}</small>
            <strong>{title}</strong>
            <p>{hint}</p>
          </a>
        ))}
      </div>
      {children}
      <Triage r={ordered[0]} link={link} />
      <div className="v-columns">
        <Panel
          title="Priority incident queue"
          icon={AlertTriangle}
          aside={<a href={link('priority')}>View full queue →</a>}
        >
          <div className="v-priority-list">
            {ordered.slice(0, 4).map((r) => (
              <a key={r.incident_id} href={link('orchestrator', r.incident_id)}>
                <Glyph row={r} />
                <div>
                  <strong>
                    <code>{r.incident_id}</code> {titleCase(category(r))}
                  </strong>
                  <small>{r.address || 'Location unverified'}</small>
                </div>
                <span>{band(r)}</span>
                <b>View details →</b>
              </a>
            ))}
            {!rows.length && <p>No incidents in your queue.</p>}
          </div>
        </Panel>
        <div className="v-stack">
          <Panel
            title="Incident distribution"
            icon={ChartNoAxesCombined}
            aside={<code>{rows.length} total</code>}
          >
            <Bars items={counts(rows, category)} total={rows.length} />
          </Panel>
          <Panel title="Sector capabilities" icon={Building2}>
            <div className="v-facts">
              {[
                ['Health / EMS', 'TRV-health'],
                ['Police assistance', 'TRV-police'],
                ['Fire & rescue', 'TRV-fire'],
                ['Municipal services', 'TRV-municipal'],
              ].map(([label, id]) => (
                <div key={id}>
                  <small>{label}</small>
                  <strong>{active.filter((r) => r.department === id).length} routed</strong>
                </div>
              ))}
            </div>
          </Panel>
        </div>
      </div>
    </>
  );
}
export function Analytics({ rows, more }: { rows: Incident[]; more?: ReactNode }) {
  const daily = counts(rows, (r) => new Date(r.received * 1000).toISOString().slice(0, 10)).sort(([a], [b]) =>
    a.localeCompare(b),
  );
  const max = Math.max(1, ...daily.map(([, n]) => n));
  const pts = daily.map(([, n], i) => [
    daily.length === 1 ? 225 : 35 + (380 * i) / (daily.length - 1),
    142 - (112 * n) / max,
  ]);
  const dist = counts(rows, band);
  let offset = 0;
  const colors: Record<string, string> = {
    Critical: '#ce5062',
    High: '#d58a21',
    Medium: '#cead79',
    Low: '#138a70',
    'Awaiting review': '#888',
  };
  const stops = dist.map(([k, n]) => {
    const from = offset;
    offset += (100 * n) / rows.length;
    return colors[k] + ' ' + from + '% ' + offset + '%';
  });
  const finished = rows.filter((r) => r.completed_at);
  const scores = rows
    .map((r) => r.priority_score ?? r.sampleScore)
    .filter((s): s is number => s !== undefined);
  return (
    <>
      <Metrics
        items={[
          ['Total evaluated', String(rows.length), 'Unique incidents', FileText],
          [
            'Average priority score',
            scores.length ? Math.round(scores.reduce((a, b) => a + b, 0) / scores.length) + ' / 100' : '—',
            'Demonstration ranking policy',
            Siren,
          ],
          ['Resolved incidents', String(rows.filter(resolved).length), 'Verified lifecycle', CheckCheck],
          [
            'Avg resolution time',
            finished.length
              ? (
                  finished.reduce((n, r) => n + r.completed_at! - r.received, 0) /
                  3600 /
                  finished.length
                ).toFixed(1) + ' h'
              : '—',
            'Verified completion timestamps',
            Timer,
          ],
        ]}
      />
      <div className="v-chart-grid">
        <Panel title="Incident inflow over time" icon={Activity}>
          {daily.length ? (
            <>
              <svg className="v-plot" viewBox="0 0 452 170" role="img" aria-label="Daily incident counts">
                {[0, 1, 2, 3, 4].map((i) => (
                  <g key={i}>
                    <line x1="33" x2="423" y1={142 - i * 28} y2={142 - i * 28} />
                    <text x="5" y={145 - i * 28}>
                      {+((max * i) / 4).toFixed(1)}
                    </text>
                  </g>
                ))}
                <polyline
                  points={pts.map((p) => p.join(',')).join(' ')}
                  fill="none"
                  stroke="#800020"
                  strokeWidth="2"
                />
                {pts.map(([x, y], i) => (
                  <circle key={i} cx={x} cy={y} r="4">
                    <title>{daily[i].join(' · ')}</title>
                  </circle>
                ))}
              </svg>
              <div className="v-axis">
                <small>{daily[0][0]}</small>
                <small>{daily.at(-1)?.[0]}</small>
              </div>
            </>
          ) : (
            <p className="v-empty">No recorded intake yet.</p>
          )}
        </Panel>
        <Panel title="Risk level distribution" icon={ShieldCheck}>
          <div
            className="v-donut"
            role="img"
            aria-label={dist.map(([k, n]) => k + ' ' + n).join(', ') || 'No incidents'}
            style={{ background: stops.length ? 'conic-gradient(' + stops.join(',') + ')' : undefined }}
          >
            <span>
              {rows.length}
              <small>incidents</small>
            </span>
          </div>
          <div className="v-legend">
            {dist.map(([k, n]) => (
              <span key={k}>
                <i style={{ background: colors[k] }} />
                {k} ({n})
              </span>
            ))}
          </div>
        </Panel>
      </div>
      <Panel title="Category distribution" icon={Layers}>
        <Bars items={counts(rows, category)} total={rows.length} />
      </Panel>
      {more}
    </>
  );
}
