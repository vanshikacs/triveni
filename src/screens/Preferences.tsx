import { workspaceSession } from '../lib/workspace';
import { useEffect, useState } from 'react';
import { api, request } from '../lib/live';
import { readPhoto, useTask } from '../lib/workflow';
import { useInterface } from '../lib/interface';
import { useCaseDirectory } from '../lib/caseDirectory';
import lgd from '../../data/lgd_up.json';

const defaults = {
  display_name: '',
  district: '',
  locality: '',
  language: 'en' as 'en' | 'hi',
  avatar: 'initials',
  public_ranking: false,
  notifications: true,
  large_text: false,
  reduce_motion: false,
};
type Settings = typeof defaults;
function apply(p: Settings) {
  for (const k of ['large_text', 'reduce_motion', 'notifications'] as const) {
    localStorage.setItem('triveni-' + k, String(p[k]));
  }
  document.documentElement.dataset.large = String(p.large_text);
  document.documentElement.dataset.motion = String(p.reduce_motion);
  window.dispatchEvent(new Event('triveni-preferences'));
}
export default function Preferences() {
  const { locale, setLocale } = useInterface(),
    [token, setToken] = useState(workspaceSession.getItem('triveni-citizen-session') || ''),
    [p, set] = useState<Settings>(defaults);
  const [ready, setReady] = useState(false),
    [msg, setMsg] = useState(''),
    [version, bump] = useState(0),
    [error, setError] = useState(''),
    task = useTask();
  const [photo, setPhoto] = useState(''),
    [hasPhoto, setHasPhoto] = useState(false),
    [photoVersion, refreshPhoto] = useState(0);
  const photoTask = useTask(),
    directory = useCaseDirectory();
  useEffect(() => {
    let active = true,
      url = '';
    setPhoto('');
    if (!token || !hasPhoto) return;
    void photoTask.run(async () => {
      const res = await fetch(api + '/citizen/profile/photo', {
        headers: { Authorization: 'Bearer ' + token },
        cache: 'no-store',
        signal: AbortSignal.timeout(15000),
      });
      if (!res.ok) throw Error('Profile photo unavailable.');
      const blob = await res.blob();
      if (active) {
        url = URL.createObjectURL(blob);
        setPhoto(url);
      }
    });
    return () => {
      active = false;
      if (url) URL.revokeObjectURL(url);
    };
  }, [token, hasPhoto, photoVersion]);
  async function savePhoto(file: File | null) {
    if (file && file.size > 650000) throw Error('Choose a profile photo up to 650 KB.');
    await request(
      '/citizen/profile/photo',
      { Authorization: 'Bearer ' + token },
      { image: file ? await readPhoto(file) : null },
    );
    setHasPhoto(!!file);
    refreshPhoto((v) => v + 1);
  }
  useEffect(() => {
    const f = () => setToken(workspaceSession.getItem('triveni-citizen-session') || '');
    window.addEventListener('triveni-account', f);
    return () => window.removeEventListener('triveni-account', f);
  }, []);
  useEffect(() => {
    let active = true;
    setMsg('');
    setReady(false);
    setError('');
    const result = token
      ? request<Settings & { has_photo?: boolean }>('/citizen/profile', { Authorization: 'Bearer ' + token })
      : Promise.resolve({
          ...defaults,
          language: locale,
          large_text: localStorage.getItem('triveni-large_text') === 'true',
          reduce_motion: localStorage.getItem('triveni-reduce_motion') === 'true',
          notifications: localStorage.getItem('triveni-notifications') !== 'false',
          ...JSON.parse(workspaceSession.getItem('triveni-guest-preferences') || '{}'),
        });
    result
      .then((v) => {
        if (active) {
          const { has_photo, ...prefs } = v;
          setHasPhoto(!!has_photo);
          set(prefs);
          setReady(true);
          apply(prefs);
          if (token) setLocale(prefs.language);
        }
      })
      .catch((e) => {
        if (active) setError(String(e));
      });
    return () => {
      active = false;
    };
  }, [token, version]);
  function field<K extends keyof Settings>(key: K, v: Settings[K]) {
    set((s) => ({ ...s, [key]: v }));
    setMsg('');
  }
  return (
    <section className="service-card space-y-3">
      <h2>Profile and preferences</h2>
      {error ? (
        <p role="alert">
          {error} <button onClick={() => bump((v) => v + 1)}>Retry</button>
        </p>
      ) : !ready ? (
        <p>Loading profile…</p>
      ) : (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void task.run(async () => {
              if (token) await request('/citizen/profile', { Authorization: 'Bearer ' + token }, p);
              else
                workspaceSession.setItem(
                  'triveni-guest-preferences',
                  JSON.stringify({ ...p, public_ranking: false }),
                );
              apply(p);
              setLocale(p.language);
              setMsg(token ? 'Account preferences saved.' : 'Preferences saved in this tab.');
            });
          }}
        >
          <div className="profile-avatar" aria-label="Profile avatar">
            {photo ? (
              <img alt="Private profile" src={photo} />
            ) : p.avatar === 'initials' ? (
              p.display_name.trim()[0] || '•'
            ) : (
              { leaf: '❧', sun: '☀', flower: '✿' }[p.avatar]
            )}
          </div>
          {token && (
            <div>
              <label>
                Private profile picture · up to 650 KB
                <input
                  type="file"
                  accept="image/png,image/jpeg"
                  className="field"
                  disabled={photoTask.busy}
                  onChange={(e) => {
                    const file = e.target.files?.[0];
                    if (file) void photoTask.run(() => savePhoto(file));
                  }}
                />
              </label>
              {hasPhoto && (
                <button
                  type="button"
                  disabled={photoTask.busy}
                  onClick={() => void photoTask.run(() => savePhoto(null))}
                >
                  Remove picture
                </button>
              )}
              {photoTask.error && <p role="alert">{photoTask.error}</p>}
            </div>
          )}
          <div className="form-grid">
            <label>
              Chosen display name
              <input
                className="field"
                maxLength={60}
                value={p.display_name}
                required={p.public_ranking}
                onChange={(e) => field('display_name', e.target.value)}
              />
            </label>
            <label>
              Profile avatar
              <select className="field" value={p.avatar} onChange={(e) => field('avatar', e.target.value)}>
                {['initials', 'leaf', 'sun', 'flower'].map((v) => (
                  <option key={v}>{v}</option>
                ))}
              </select>
            </label>
            <label>
              Preferred district
              <select
                className="field"
                value={p.district}
                onChange={(e) => field('district', e.target.value)}
              >
                <option value="">Choose a district</option>
                {lgd.entities
                  .filter((n) => n.kind === 'district')
                  .map((n) => (
                    <option key={n.id} value={n.id}>
                      {n.name}
                    </option>
                  ))}
              </select>
            </label>
            <label>
              Preferred locality
              <input
                className="field"
                maxLength={120}
                value={p.locality}
                onChange={(e) => field('locality', e.target.value)}
              />
            </label>
            <label>
              Preferred language
              <select
                className="field"
                value={p.language}
                onChange={(e) => field('language', e.target.value as Settings['language'])}
              >
                <option value="en">English</option>
                <option value="hi">हिन्दी</option>
              </select>
            </label>
          </div>
          <fieldset>
            <legend>Accessibility, notifications and privacy</legend>
            {(
              [
                ['large_text', 'Larger interface text'],
                ['reduce_motion', 'Reduce interface motion'],
                ['notifications', 'Show in-app update badges'],
                ['public_ranking', 'Publish my chosen name in eligible citizen rankings'],
              ] as const
            ).map(([k, label]) => (
              <label className="check-row" key={k}>
                <input
                  type="checkbox"
                  checked={p[k]}
                  disabled={k === 'public_ranking' && !token}
                  onChange={(e) => field(k, e.target.checked)}
                />{' '}
                {label}
              </label>
            ))}
          </fieldset>
          <button className="primary-link" disabled={task.busy}>
            Save preferences
          </button>{' '}
          <span role="status">{msg}</span>
          {task.error && <p role="alert">{task.error}</p>}
        </form>
      )}
      <h3>Complaint activity</h3>
      {directory.busy ? (
        <p>Loading activity…</p>
      ) : directory.error ? (
        <p role="alert">
          {directory.error} <button onClick={directory.retry}>Retry</button>
        </p>
      ) : (
        <p>
          {directory.rows.length} accessible complaints ·{' '}
          {directory.rows.filter((r) => r.status === 'verified').length} verified
        </p>
      )}
      <a href="#history">My Complaints</a> · <a href="#samman">My verified contributions</a>
    </section>
  );
}
