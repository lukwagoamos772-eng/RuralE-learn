import { el } from './utils.js';
import { skeleton, errorState } from '../components/loading.js';
const routes = [];
let view = null;
export function route(pattern, handler) {
  const keys = [];
  const re = new RegExp('^' + pattern.replace(/:([a-z_]+)/g, (_, k) => { keys.push(k); return '([^/]+)'; }) + '$');
  routes.push({ re, keys, handler });
}
function match(path) {
  for (const r of routes) {
    const m = r.re.exec(path);
    if (m) return { handler: r.handler, params: Object.fromEntries(r.keys.map((k, i) => [k, decodeURIComponent(m[i + 1])])) };
  }
  return null;
}
export function mountView(node) { view = node; }
export async function render() {
  if (!view) return;
  const path = location.pathname.endsWith('/') ? location.pathname : location.pathname + '/';
  const found = match(path);
  view.replaceChildren(skeleton());
  window.dispatchEvent(new CustomEvent('rl:route', { detail: path }));
  if (!found) { view.replaceChildren(errorState({ status: 404, message: 'This page does not exist.' })); return; }
  try {
    const node = await found.handler(found.params);
    view.replaceChildren(node);
    view.classList.remove('view-enter'); void view.offsetWidth; view.classList.add('view-enter');
    const h1 = view.querySelector('h1'); if (h1) { document.title = `${h1.textContent} · RuralLearn`; h1.setAttribute('tabindex', '-1'); }
    window.scrollTo(0, 0);
  } catch (e) { view.replaceChildren(errorState(e, render)); }
}
export function navigate(path, { replace = false } = {}) {
  if (path === location.pathname + location.search) return render();
  history[replace ? 'replaceState' : 'pushState']({}, '', path);
  return render();
}
export function startRouter() {
  window.addEventListener('popstate', render);
  document.addEventListener('click', (e) => {
    const a = e.target.closest('a[data-link]');
    if (!a || e.defaultPrevented || e.metaKey || e.ctrlKey || e.shiftKey || a.target === '_blank') return;
    const url = new URL(a.href, location.href);
    if (url.origin !== location.origin) return;
    e.preventDefault(); document.body.classList.remove('drawer-open'); navigate(url.pathname + url.search);
  });
  return render();
}
export const page = (title, ...children) => el('section', { class: 'stack' }, el('div', { class: 'page-head' }, el('h1', {}, title)), children);
