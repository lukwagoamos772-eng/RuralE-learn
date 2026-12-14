import { api } from '../core/api.js';
import { currentUser } from '../core/auth.js';
import { el } from '../core/utils.js';
import { page } from '../core/router.js';
import { dataTable } from '../components/data-table.js';
import { emptyState, errorState } from '../components/loading.js';
import { toastError } from '../components/toast.js';

export function reportsPage() {
  const admin = currentUser().role === 'ADMIN';
  const kinds = [['student_performance', 'Student performance'], ['course_performance', 'Course performance'], ['attendance', 'Attendance'], ['quiz', 'Quiz results'], ['assignment', 'Assignments'], ...(admin ? [['teacher', 'Teacher report'], ['usage', 'Usage'], ['system', 'System']] : [])];
  const kind = el('select', { 'aria-label': 'Report', style: 'min-height:44px' }, kinds.map(([v, l]) => el('option', { value: v }, l)));
  const course = el('select', { 'aria-label': 'Course filter', style: 'min-height:44px' }, el('option', { value: '' }, 'All courses'));
  api.list('/courses/', admin ? {} : { mine: 1 }).then((rows) => rows.forEach((c) => course.append(el('option', { value: c.id }, c.title)))).catch(() => {});
  const out = el('div');
  const params = () => ({ course: course.value });
  async function run() {
    out.replaceChildren(el('span', { class: 'spinner' }));
    try { const d = await api.get(`/reports/${kind.value}/`, params());
      out.replaceChildren(d.rows.length ? el('div', { class: 'stack' }, el('h2', {}, d.title), dataTable({ rows: d.rows.map((r) => Object.fromEntries(r.map((c, i) => [i, c]))), columns: d.headers.map((h, i) => ({ label: h, render: (r) => (r[i] === '' ? '—' : String(r[i])) })) })) : emptyState('No data for this report yet'));
    } catch (e) { out.replaceChildren(errorState(e, run)); }
  }
  const exp = (fmt) => el('button', { class: 'btn', type: 'button', onclick: () => {
    if (fmt === 'html') return api.download(`/reports/${kind.value}/`, `${kind.value}.html`, { ...params(), export: 'html' }).catch(toastError);
    api.download(`/reports/${kind.value}/`, `${kind.value}.${fmt}`, { ...params(), export: fmt }).catch(toastError); } }, `Export ${fmt.toUpperCase()}`);
  return page('Reports', el('div', { class: 'toolbar' }, kind, course, el('button', { class: 'btn btn-primary', type: 'button', onclick: run }, 'Generate'), exp('csv'), exp('pdf'), exp('html')), out);
}
