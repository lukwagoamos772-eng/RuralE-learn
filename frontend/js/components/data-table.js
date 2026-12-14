import { el } from '../core/utils.js';
/** columns: [{key,label,render?(row)}]; actions(row) returns array of nodes. Cells carry data-label for the mobile card layout. */
export function dataTable({ columns, rows, actions }) {
  const head = el('tr', {}, columns.map((c) => el('th', { scope: 'col' }, c.label)), actions ? el('th', { scope: 'col' }, 'Actions') : null);
  const body = rows.map((row) => el('tr', {}, columns.map((c) => el('td', { 'data-label': c.label }, c.render ? c.render(row) : (row[c.key] ?? '—'))),
    actions ? el('td', { class: 'actions' }, actions(row)) : null));
  return el('div', { class: 'table-wrap' }, el('table', {}, el('thead', {}, head), el('tbody', {}, body)));
}
