import { el } from '../core/utils.js';
export function paginator({ count, page, pageSize = 20, onPage }) {
  const pages = Math.max(1, Math.ceil(count / pageSize));
  if (pages <= 1) return el('span');
  return el('nav', { class: 'pager', 'aria-label': 'Pagination' },
    el('button', { class: 'btn btn-sm', type: 'button', disabled: page <= 1, onclick: () => onPage(page - 1) }, 'Previous'),
    el('span', { class: 'small' }, `Page ${page} of ${pages} (${count} items)`),
    el('button', { class: 'btn btn-sm', type: 'button', disabled: page >= pages, onclick: () => onPage(page + 1) }, 'Next'));
}
