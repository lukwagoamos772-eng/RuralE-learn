import { api } from '../core/api.js';
import { el, fmtDate, badge, progressBar, titleCase } from '../core/utils.js';
import { page } from '../core/router.js';
import { dataTable } from '../components/data-table.js';
import { emptyState, load } from '../components/loading.js';
import { barChart } from '../charts/charts.js';

const children = () => api.list('/parents/children/');
const perChild = (title, render, emptyMsg = 'No linked children yet. Ask the administrator to link your account.') => {
  const host = el('div');
  load(host, async () => { const kids = await children(); return Promise.all(kids.map(async (k) => ({ kid: k, data: await api.get(`/parents/children/${k.id}/overview/`) }))); },
    (list) => list.length ? el('div', { class: 'stack' }, list.map(({ kid, data }) => el('section', { class: 'card' }, el('h2', {}, kid.full_name), render(data)))) : emptyState('No children linked', emptyMsg, null, 'users'));
  return page(title, host);
};
export const childrenPage = () => { const host = el('div'); load(host, children, (rows) => rows.length ? el('div', { class: 'grid cols-auto' }, rows.map((k) => el('div', { class: 'card' }, el('h3', {}, k.full_name), el('p', { class: 'muted small' }, k.email)))) : emptyState('No children linked', 'Ask the administrator to link your account.', null, 'users')); return page('My children', host); };
export const childProgressPage = () => perChild('Child progress', (d) => (d.courses.length ? el('div', { class: 'grid cols-2' }, el('div', {}, barChart(d.courses.map((c) => ({ label: c.title, value: c.progress })), { max: 100, unit: '%' })), el('div', {}, d.courses.map((c) => el('div', { style: 'margin-bottom:.8rem' }, el('div', { class: 'row between' }, c.title, badge(titleCase(c.status))), progressBar(c.progress))))) : el('p', { class: 'muted' }, 'Not enrolled in any course yet.')));
export const childAttendancePage = () => perChild('Attendance', (d) => el('div', { class: 'row' }, badge(`Rate: ${d.attendance.rate != null ? d.attendance.rate + '%' : '—'}`, 'info'), badge(`Present ${d.attendance.present}`, 'success'), badge(`Late ${d.attendance.late}`, 'warning'), badge(`Absent ${d.attendance.absent}`, 'danger')));
export const childResultsPage = () => perChild('Results', (d) => el('div', { class: 'stack' },
  el('h3', {}, 'Quizzes'), d.quiz_results.length ? dataTable({ rows: d.quiz_results, columns: [{ label: 'Quiz', render: (r) => r.quiz }, { label: 'Score', render: (r) => (r.percentage != null ? `${r.percentage}% (${r.grade})` : 'Pending') }, { label: 'Date', render: (r) => fmtDate(r.date) }] }) : el('p', { class: 'muted' }, 'No quiz results yet.'),
  el('h3', {}, 'Assignments'), d.assignment_results.length ? dataTable({ rows: d.assignment_results, columns: [{ label: 'Assignment', render: (r) => r.assignment }, { label: 'Course', render: (r) => r.course }, { label: 'Status', render: (r) => badge(titleCase(r.status)) }, { label: 'Marks', render: (r) => (r.marks != null ? `${r.marks}/${r.max_marks}` : '—') }] }) : el('p', { class: 'muted' }, 'No assignments yet.')));
