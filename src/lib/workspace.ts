export const hostedJury = window.location.pathname.startsWith('/jury-workspace/');
export const presentation = window.location.pathname.startsWith('/presentation/');
export const mountPath = presentation ? '/presentation' : hostedJury ? '/jury-workspace' : '';
const prefix = presentation ? 'triveni-presentation:' : hostedJury ? 'triveni-hosted-jury:' : '';
const keyFor = (key: string) => prefix + key;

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
