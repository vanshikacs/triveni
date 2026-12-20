export const hostedJury = window.location.pathname.startsWith('/jury-workspace/');
export const presentation = window.location.pathname.startsWith('/presentation/');
export const mountPath = presentation ? '/presentation' : hostedJury ? '/jury-workspace' : '';
const presentationPrefix = 'triveni-presentation:';
const prefix = presentation ? presentationPrefix : hostedJury ? 'triveni-hosted-jury:' : '';
const keyFor = (key: string) => prefix + key;
export const rememberedDeviceKey = keyFor('triveni-remembered-citizen');

export async function openPresentationDesk(pin: string) {
  // Opening the gated index lets the browser challenge the presenter and set the scoped cookie.
  const gate = await fetch('/presentation/', { cache: 'no-store', redirect: 'error' });
  if (!gate.ok) throw new Error('Unlock the protected presentation workspace to use your demo PIN.');
  const response = await fetch('/presentation/api/staff/login', {
    method: 'POST', cache: 'no-store', redirect: 'error',
    headers: { Authorization: 'Bearer ' + pin, 'Content-Type': 'application/json' },
    body: '{}', signal: AbortSignal.timeout(30000),
  });
  if (response.status === 401) throw new Error('Unlock the protected presentation workspace to use your demo PIN.');
  const session = await response.json();
  if (!response.ok) throw new Error(typeof session.detail === 'string' ? session.detail : 'Presentation sign-in failed.');
  if (!session.token || session.profile !== 'central_grievance_officer' || session.role !== 'officer') {
    throw new Error('The central grievance officer session is unavailable.');
  }
  window.sessionStorage.setItem(presentationPrefix + 'triveni-staff-session', JSON.stringify(session));
  window.location.assign('/presentation/#desk');
}

// A presenter can keep a genuine receipt and a fictional receipt in the same tab.
export const workspaceSession = {
  getItem: (key: string) => window.sessionStorage.getItem(keyFor(key)),
  setItem: (key: string, value: string) => window.sessionStorage.setItem(keyFor(key), value),
  removeItem: (key: string) => window.sessionStorage.removeItem(keyFor(key)),
  clear() {
    for (const key of Object.keys(window.sessionStorage)) {
      if (prefix ? key.startsWith(prefix) : key.startsWith('triveni-') && !key.startsWith('triveni-hosted-jury:') && !key.startsWith('triveni-presentation:')) {
        window.sessionStorage.removeItem(key);
      }
    }
  },
};
