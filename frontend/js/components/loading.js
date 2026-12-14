import { el } from '../core/utils.js';
import { icon } from '../core/icons.js';
export const skeleton = (n = 4) => el('div', { 'aria-busy': 'true', 'aria-label': 'Loading' }, el('span', { class: 'skeleton tall' }), Array.from({ length: n }, () => el('span', { class: 'skeleton' })));
export const spinner = () => el('span', { class: 'spinner', role: 'status', 'aria-label': 'Loading' });
export function emptyState(title, text = '', action = null, iconName = 'folder') {
  return el('div', { class: 'empty' }, icon(iconName), el('h3', {}, title), text ? el('p', { class: 'muted' }, text) : null, action);
}
export function errorState(err, retry) {
  const status = err && err.status;
  const title = status === 403 ? 'Permission denied' : status === 404 ? 'Not found' : status === 0 ? 'Network problem' : status >= 500 ? 'Server unavailable' : 'Something went wrong';
  return el('div', { class: 'error-state', role: 'alert' }, icon(status === 0 ? 'wifi' : 'alert'), el('h3', {}, title), el('p', { class: 'muted' }, (err && err.message) || 'Please try again.'),
    retry ? el('button', { class: 'btn btn-primary', type: 'button', onclick: retry }, 'Try again') : null, ' ', el('a', { class: 'btn', href: '/' }, 'Go home'));
}
/** Show skeleton in `host`, run loader, render result or error state. */
export async function load(host, loader, render) {
  host.replaceChildren(skeleton());
  try { const data = await loader(); host.replaceChildren(render(data)); }
  catch (e) { host.replaceChildren(errorState(e, () => load(host, loader, render))); }
}
