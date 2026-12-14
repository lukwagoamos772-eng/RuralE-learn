/** The single API layer: base URL, JWT auth, silent refresh, errors, uploads and downloads. */
import { storage } from './storage.js';
const BASE = '/api/v1';
export class ApiError extends Error {
  constructor(message, status = 0, errors = {}) { super(message); this.status = status; this.errors = errors; }
}
export const tokens = {
  get access() { return storage.get('rl_access'); }, get refresh() { return storage.get('rl_refresh'); },
  set({ access, refresh }) { if (access) storage.set('rl_access', access); if (refresh) storage.set('rl_refresh', refresh); },
  clear() { storage.remove('rl_access'); storage.remove('rl_refresh'); },
};
let refreshing = null;
function refreshAccess() {
  if (!refreshing) {
    refreshing = (async () => {
      if (!tokens.refresh) throw new Error('no refresh token');
      const res = await fetch(`${BASE}/auth/refresh/`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ refresh: tokens.refresh }) });
      if (!res.ok) throw new Error('refresh failed');
      const data = await res.json(); tokens.set(data);
    })().finally(() => { refreshing = null; });
  }
  return refreshing;
}
function sessionExpired() {
  tokens.clear();
  window.dispatchEvent(new CustomEvent('rl:session-expired'));
  if (!location.pathname.startsWith('/login')) location.href = '/login/?expired=1&next=' + encodeURIComponent(location.pathname);
}
const url = (path, params) => {
  const q = new URLSearchParams(); for (const [k, v] of Object.entries(params || {})) if (v !== '' && v != null) q.set(k, v);
  return BASE + path + (q.toString() ? `?${q}` : '');
};
async function parse(res) { const ct = res.headers.get('content-type') || ''; return ct.includes('json') ? res.json().catch(() => null) : null; }
function toError(res, data) {
  const msg = (data && data.message) || (res.status >= 500 ? 'The server had a problem. Please try again.' : res.status === 403 ? 'You do not have permission to do that.' : 'Request failed.');
  return new ApiError(msg, res.status, (data && data.errors) || {});
}
export async function request(path, { method = 'GET', body, params, auth = true, headers = {}, _retry = true } = {}) {
  const init = { method, headers: { Accept: 'application/json', ...headers } };
  if (auth && tokens.access) init.headers.Authorization = `Bearer ${tokens.access}`;
  if (body instanceof FormData) init.body = body;
  else if (body !== undefined) { init.headers['Content-Type'] = 'application/json'; init.body = JSON.stringify(body); }
  let res;
  try { res = await fetch(url(path, params), init); } catch { throw new ApiError('Cannot reach the server. Check your connection and try again.', 0); }
  if (res.status === 401 && auth && _retry && tokens.refresh) {
    try { await refreshAccess(); } catch { sessionExpired(); throw new ApiError('Your session has expired.', 401); }
    return request(path, { method, body, params, auth, headers, _retry: false });
  }
  if (res.status === 401 && auth && !_retry) { sessionExpired(); throw new ApiError('Your session has expired.', 401); }
  if (res.status === 204) return null;
  const data = await parse(res);
  if (!res.ok) throw toError(res, data);
  return data;
}
export const api = {
  get: (p, params) => request(p, { params }),
  post: (p, body, opts = {}) => request(p, { method: 'POST', body, ...opts }),
  put: (p, body) => request(p, { method: 'PUT', body }),
  patch: (p, body) => request(p, { method: 'PATCH', body }),
  del: (p) => request(p, { method: 'DELETE' }),
  async list(p, params) { const d = await request(p, { params: { page_size: 100, ...params } }); return Array.isArray(d) ? d : d.results; },
  /** multipart upload with progress callback (fetch cannot report upload progress) */
  upload(path, formData, { method = 'POST', onProgress } = {}) {
    return new Promise((resolve, reject) => {
      const send = (retry) => {
        const xhr = new XMLHttpRequest();
        xhr.open(method, BASE + path);
        if (tokens.access) xhr.setRequestHeader('Authorization', `Bearer ${tokens.access}`);
        xhr.setRequestHeader('Accept', 'application/json');
        if (onProgress && xhr.upload) xhr.upload.onprogress = (e) => e.lengthComputable && onProgress(Math.round((100 * e.loaded) / e.total));
        xhr.onerror = () => reject(new ApiError('Upload failed. Check your connection and try again.', 0));
        xhr.onload = async () => {
          if (xhr.status === 401 && retry && tokens.refresh) { try { await refreshAccess(); return send(false); } catch { sessionExpired(); return reject(new ApiError('Your session has expired.', 401)); } }
          let data = null; try { data = JSON.parse(xhr.responseText); } catch { /* not json */ }
          if (xhr.status >= 200 && xhr.status < 300) resolve(data);
          else reject(new ApiError((data && data.message) || 'Upload failed.', xhr.status, (data && data.errors) || {}));
        };
        xhr.send(formData);
      };
      send(true);
    });
  },
  async download(path, filename, params) {
    const doFetch = () => fetch(url(path, params), { headers: tokens.access ? { Authorization: `Bearer ${tokens.access}` } : {} });
    let res; try { res = await doFetch(); } catch { throw new ApiError('Cannot reach the server.', 0); }
    if (res.status === 401 && tokens.refresh) { await refreshAccess().catch(sessionExpired); res = await doFetch(); }
    if (!res.ok) throw toError(res, await parse(res));
    const blobUrl = URL.createObjectURL(await res.blob());
    const a = document.createElement('a'); a.href = blobUrl; a.download = filename; document.body.append(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(blobUrl), 4000);
  },
};
