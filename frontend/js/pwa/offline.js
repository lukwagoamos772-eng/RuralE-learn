/** Connection status, queued progress sync and notification polling (the polling fallback for real-time features). */
import { api } from '../core/api.js';
import { storage } from '../core/storage.js';
import { el } from '../core/utils.js';
const QUEUE_KEY = 'rl_sync_queue';
let badge; let state = navigator.onLine ? 'online' : 'offline';
const LABELS = { online: 'Online', offline: 'Offline', syncing: 'Syncing…', synced: 'Synced', failed: 'Sync failed' };
function paint() { if (badge) { badge.textContent = LABELS[state]; badge.className = `sync ${state === 'offline' || state === 'failed' ? 'offline' : 'ok'}`; } }
export function syncBadge() { badge = el('span', { class: 'sync', role: 'status', 'aria-live': 'polite' }); paint(); return badge; }
const queue = () => storage.getJSON(QUEUE_KEY, []);
/** Send a small POST now, or keep it and replay when the connection returns. Only non-sensitive progress updates are queued. */
export async function sendOrQueue(path, body) {
  if (navigator.onLine) { try { return await api.post(path, body); } catch (e) { if (e.status !== 0) throw e; } }
  const q = queue(); q.push({ path, body, at: Date.now() }); storage.setJSON(QUEUE_KEY, q.slice(-200));
  state = 'offline'; paint(); return null;
}
export async function flushQueue() {
  const q = queue(); if (!q.length) return;
  state = 'syncing'; paint(); const rest = [];
  for (const item of q) { try { await api.post(item.path, item.body); } catch (e) { if (e.status === 0) rest.push(item); } }
  storage.setJSON(QUEUE_KEY, rest);
  state = rest.length ? 'failed' : 'synced'; paint();
  setTimeout(() => { state = navigator.onLine ? 'online' : 'offline'; paint(); }, 2500);
}
window.addEventListener('online', () => { state = 'online'; paint(); flushQueue(); });
window.addEventListener('offline', () => { state = 'offline'; paint(); });
export function startNotificationPolling(onCount) {
  const tick = async () => { if (!navigator.onLine || document.hidden) return; try { const d = await api.get('/notifications/unread-count/'); onCount(d.count); } catch { /* ignore */ } };
  tick(); setInterval(tick, 30000); document.addEventListener('visibilitychange', tick); flushQueue();
}
