import { departmentName, age } from '../lib/vera';
import { human, dateTime } from '../lib/workflow';
import { breakdown, levels, metres, type MapPoint, type Office } from '../lib/geography';
import StatusAudio from '../components/StatusAudio';
import { startNewIntake } from '../lib/live';
import { useInterface, words } from '../lib/interface';

export function IncidentDetail({
  point: p,
  token,
  proof,
  caseId,
  onOffice,
}: {
  point: MapPoint;
  token?: string;
  proof?: string;
  caseId: string | null;
  onOffice: (o: Office) => void;
}) {
  const { locale } = useInterface(),
    t = (en: string, hi: string) => words(locale, en, hi);
  if (!p.case_id)
    return (
      <article className="map-facts">
        <h2>{p.area} · public area</h2>
        <p>
          {p.incident_count} distinct incidents · {p.complaint_count} complaints
        </p>
        <p>{breakdown(p.severity_counts)}</p>
        <p>Most frequent issue · {human(p.category)}</p>
        <small>Grouped around an approximate area centre.</small>
      </article>
    );
  const landmark = p.location
    ?.replace(/GPS\s+-?[\d.]+,\s*-?[\d.]+(?:\s*\(reported accuracy ±\d+ m\))?/i, '')
    .trim()
    .replace(/[,·\s]+$/, '');
  const desks = [
    ...(p.department ? [{ id: p.department, role: 'Primary' }] : []),
    ...(p.supporting || []).map((id) => ({ id, role: 'Supporting' })),
  ];
  return (
    <article className="map-facts">
      <div className="map-fact-heading">
        <span className={'geo-band ' + p.priority}>{levels[p.priority] || 'Unassessed'}</span>
        <small>{human(p.status || '')}</small>
      </div>
      <h2>{human(p.map_category || p.category)}</h2>
      <small className="incident-code">{p.incident_id}</small>
      <h3>{t('Reported location', 'बताया गया स्थान')}</h3>
      <p>{landmark || p.area || t('Location unavailable', 'स्थान उपलब्ध नहीं है')}</p>
      {p.pin ? (
        <small>
          {p.pin.lat.toFixed(5)}, {p.pin.lon.toFixed(5)}
        </small>
      ) : (
        <small>An exact incident pin is unavailable.</small>
      )}
      {p.received && (
        <p>
          {dateTime(p.received)} · {age(p.received)}
        </p>
      )}
      <h3>{t('Department responsibilities', 'विभागीय ज़िम्मेदारियाँ')}</h3>
      {!desks.length && <p>{t('Awaiting assignment.', 'आवंटन की प्रतीक्षा है।')}</p>}
      {desks.map((d) => {
        const o = p.offices?.find((r) => r.department_id === d.id);
        return (
          <div className="map-desk" key={d.id}>
            <small>{d.role}</small>
            <strong>{departmentName(d.id)}</strong>
            {o ? (
              <>
                <button className="map-inline" onClick={() => onOffice(o)}>
                  {o.name}
                </button>
                <span>
                  {metres(o.distance_m!)} {t('straight-line', 'सीधी दूरी')} ·{' '}
                  {o.demonstration
                    ? t('Fictional office', 'डेमो कार्यालय')
                    : t('Listed office', 'सूचीबद्ध कार्यालय')}
                </span>
              </>
            ) : (
              <small>
                {p.pin
                  ? 'No listed office coordinates for this desk in the reported area.'
                  : 'Distance requires an incident pin.'}
              </small>
            )}
          </div>
        );
      })}
      <h3>{t('Latest verified update', 'नवीनतम सत्यापित सूचना')}</h3>
      {p.latest ? (
        <>
          <p>{p.latest.note || human(p.latest.kind)}</p>
          <small>
            {human(p.latest.kind)} · {dateTime(p.latest.at)}
          </small>
        </>
      ) : (
        <p>No verified department update yet.</p>
      )}
      <div className="map-actions">
        {token && caseId ? (
          <>
            <a href={'#orchestrator/' + caseId}>Response Orchestrator</a>
            <a href={'#desk/' + caseId}>Operational timeline</a>
          </>
        ) : (
          proof &&
          caseId && (
            <>
              <a href={'#history/' + caseId}>{t('View complaint', 'शिकायत देखें')}</a>
              <a href={'#messages/' + caseId}>{t('Messages', 'संदेश')}</a>
            </>
          )
        )}
      </div>
      {proof && caseId && <StatusAudio cid={caseId} headers={{ 'X-Case-Token': proof }} />}
      {token && (
        <details>
          <summary>
            {p.complaint_count} linked {p.complaint_count === 1 ? 'complaint' : 'complaints'}
          </summary>
          {p.case_ids?.map((id) => (
            <a className="map-case-link" key={id} href={'#desk/' + id}>
              {id}
            </a>
          ))}
        </details>
      )}
    </article>
  );
}

export function OfficeDetail({ office: o, distance }: { office: Office; distance?: number }) {
  const real = !o.demonstration;
  return (
    <article className="map-facts office-detail">
      <small>{real ? 'Source-verified listing' : 'Fictional exercise office'}</small>
      <h2>{o.name}</h2>
      <p>
        {human(o.kind)} · {o.locality}
        {o.district && o.district !== o.locality ? ' · ' + o.district : ''}
      </p>
      {distance != null && <strong>{metres(distance)} straight-line from selected location</strong>}
      <dl>
        <dt>Address</dt>
        <dd>{o.address || 'Full address not listed'}</dd>
        {o.area_served && (
          <>
            <dt>Verified service area</dt>
            <dd>{o.area_served}</dd>
          </>
        )}
        <dt>Services</dt>
        <dd>{o.services?.length ? o.services.join(', ') : 'Service details not listed'}</dd>
      </dl>
      {real ? (
        <small>
          <a href={o.source} target="_blank" rel="noreferrer">
            Office location source
          </a>{' '}
          · Directory review due {new Date(o.verified_until * 1000).toLocaleDateString('en-IN')}
        </small>
      ) : (
        <small>Demonstration coordinates for the jury exercise.</small>
      )}
      <div className="map-actions">
        {real && (
          <a
            href={'https://www.openstreetmap.org/directions?to=' + encodeURIComponent(o.lat + ',' + o.lon)}
            target="_blank"
            rel="noreferrer"
          >
            Get directions
          </a>
        )}
        <a href={'#report/service-' + encodeURIComponent(o.kind)} onClick={startNewIntake}>
          Report a related issue
        </a>
        {real && o.verified_phone && <a href={'tel:' + o.verified_phone}>Call {o.verified_phone}</a>}
        {real && o.verified_email && <a href={'mailto:' + o.verified_email}>{o.verified_email}</a>}
        {real && o.contact_source && (
          <a href={o.contact_source} target="_blank" rel="noreferrer">
            Contact source
          </a>
        )}
      </div>
    </article>
  );
}
