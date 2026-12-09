export const hostedJury = window.location.pathname.startsWith('/jury-workspace/');
const prefix = 'triveni-hosted-jury:';
const keyFor = (key: string) => hostedJury ? prefix + key : key;

// A presenter can keep a genuine receipt and a fictional receipt in the same tab.
export const workspaceSession = {
  getItem: (key: string) => window.sessionStorage.getItem(keyFor(key)),
  setItem: (key: string, value: string) => window.sessionStorage.setItem(keyFor(key), value),
  removeItem: (key: string) => window.sessionStorage.removeItem(keyFor(key)),
  clear() {
    for (const key of Object.keys(window.sessionStorage)) {
      if (hostedJury ? key.startsWith(prefix) : key.startsWith('triveni-') && !key.startsWith(prefix)) {
        window.sessionStorage.removeItem(key);
      }
    }
  },
};
