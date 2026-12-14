import { el } from '../core/utils.js';
import { icon } from '../core/icons.js';
const FOCUSABLE = 'a[href],button:not([disabled]),input:not([disabled]),select:not([disabled]),textarea:not([disabled]),[tabindex]:not([tabindex="-1"])';
export function openModal({ title, body, actions = [], onClose, wide = false }) {
  const previous = document.activeElement;
  const titleId = 'modal-' + Math.random().toString(36).slice(2);
  const closeBtn = el('button', { type: 'button', class: 'btn btn-ghost btn-icon', 'aria-label': 'Close dialog' }, icon('x'));
  const modal = el('div', { class: 'modal', role: 'dialog', 'aria-modal': 'true', 'aria-labelledby': titleId, style: wide ? 'max-width:900px' : null },
    el('header', {}, el('h2', { id: titleId }, title), closeBtn), el('div', { class: 'modal-body' }, body), actions.length ? el('footer', {}, actions) : null);
  const backdrop = el('div', { class: 'modal-backdrop' }, modal);
  function close() { document.removeEventListener('keydown', onKey); backdrop.remove(); if (previous && previous.focus) previous.focus(); if (onClose) onClose(); }
  function onKey(e) {
    if (e.key === 'Escape') return close();
    if (e.key !== 'Tab') return;
    const items = [...modal.querySelectorAll(FOCUSABLE)]; if (!items.length) return;
    const first = items[0], last = items[items.length - 1];
    if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); } else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
  }
  closeBtn.addEventListener('click', close);
  backdrop.addEventListener('mousedown', (e) => { if (e.target === backdrop) close(); });
  document.addEventListener('keydown', onKey);
  document.body.append(backdrop);
  const first = modal.querySelector('input,select,textarea') || closeBtn; first.focus();
  return { close, modal };
}
export function confirmDialog(message, { confirmLabel = 'Confirm', danger = false, title = 'Please confirm' } = {}) {
  return new Promise((resolve) => {
    let done = false; const finish = (v) => { if (!done) { done = true; resolve(v); } };
    const ok = el('button', { type: 'button', class: `btn ${danger ? 'btn-danger' : 'btn-primary'}`, onclick: () => { finish(true); m.close(); } }, confirmLabel);
    const cancel = el('button', { type: 'button', class: 'btn', onclick: () => m.close() }, 'Cancel');
    const m = openModal({ title, body: el('p', {}, message), actions: [cancel, ok], onClose: () => finish(false) });
  });
}
