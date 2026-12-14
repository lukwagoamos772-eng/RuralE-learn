import { el } from '../core/utils.js';
import { icon } from '../core/icons.js';
let host;
function ensureHost() {
  if (!host) { host = el('div', { class: 'toasts', role: 'region', 'aria-label': 'Notifications', 'aria-live': 'polite' }); document.body.append(host); }
  return host;
}
const ICONS = { success: 'check', error: 'alert', warning: 'alert', info: 'bell' };
export function toast(message, type = 'info', ms = 4500) {
  const node = el('div', { class: `toast ${type}`, role: type === 'error' ? 'alert' : 'status' }, icon(ICONS[type]), el('span', {}, message));
  ensureHost().append(node);
  setTimeout(() => node.remove(), ms);
  return node;
}
export const toastError = (e) => toast(e && e.message ? e.message : 'Something went wrong.', 'error');
