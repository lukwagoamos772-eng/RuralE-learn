import { el } from '../core/utils.js';
let deferred = null;
export function registerServiceWorker() {
  if ('serviceWorker' in navigator) window.addEventListener('load', () => navigator.serviceWorker.register('/service-worker.js').catch(() => {}));
}
window.addEventListener('beforeinstallprompt', (e) => {
  e.preventDefault(); deferred = e;
  const btn = el('button', { class: 'btn btn-primary btn-sm', type: 'button', style: 'position:fixed;left:1rem;bottom:calc(1rem + env(safe-area-inset-bottom));z-index:150' }, 'Install RuralLearn');
  btn.addEventListener('click', async () => { btn.remove(); deferred.prompt(); await deferred.userChoice; deferred = null; });
  document.body.append(btn);
});
