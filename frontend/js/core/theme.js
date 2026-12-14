import { storage } from './storage.js';
import { el } from './utils.js';
export function getTheme() { const t = storage.get('rl_theme', 'system'); return ['light', 'dark'].includes(t) ? t : 'system'; }
export function setTheme(mode) {
  if (mode === 'light' || mode === 'dark') { storage.set('rl_theme', mode); document.documentElement.setAttribute('data-theme', mode); }
  else { storage.remove('rl_theme'); document.documentElement.removeAttribute('data-theme'); }
}
export function themeSelect() {
  const sel = el('select', { class: 'theme-select', 'aria-label': 'Theme', onchange: (e) => setTheme(e.target.value) },
    el('option', { value: 'system' }, 'System'), el('option', { value: 'light' }, 'Light'), el('option', { value: 'dark' }, 'Dark'));
  sel.value = getTheme();
  return sel;
}
