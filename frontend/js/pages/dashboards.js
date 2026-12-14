import { api } from '../core/api.js';
import { currentUser } from '../core/auth.js';
import { el, fmtDate, fmtBytes, badge, link, progressBar, titleCase } from '../core/utils.js';
import { icon } from '../core/icons.js';
import { page } from '../core/router.js';
import { barChart, donutChart } from '../charts/charts.js';
import { load, emptyState } from '../components/loading.js';
import { toast } from '../components/toast.js';
import { shareSystemBar } from '../components/shell.js';

let freshWelcome = null;
try {
  const raw = sessionStorage.getItem('rl_welcome_user');
  if (raw) { freshWelcome = JSON.parse(raw); sessionStorage.removeItem('rl_welcome_user'); }
} catch { /* ignore */ }

const stat = (label, value, ic) => el('div', { class: 'card stat-card slide-up' }, icon(ic), el('div', {}, el('b', {}, value ?? '—'), el('span', {}, label)));
const card = (title, ...body) => el('div', { class: 'card slide-up' }, el('h2', {}, title), body);
const welcome = () => {
  const u = currentUser();
  const name = u.first_name || u.username;
  if (freshWelcome) {
    const isNew = freshWelcome.kind === 'register';
    const msg = isNew
      ? `Welcome to RuralLearn, ${name}! Your account is ready for academic excellence.`
      : `Welcome back, ${name}! Great to see you today.`;
    freshWelcome = null;
    toast(msg, 'success');
    return el('div', { class: 'alert success row between' }, el('span', {}, icon('award'), ' ', msg));
  }
  return el('p', { class: 'muted' }, `Welcome back, ${name}.`);
};

function studentView(d) {
  const att = d.attendance;
  return el('div', { class: 'stack' }, welcome(),
    el('div', { class: 'stats' }, stat('Points', d.points, 'award'), stat('Rank', d.rank ? `#${d.rank}` : '—', 'chart'), stat('Attendance', att.rate != null ? `${att.rate}%` : '—', 'check'), stat('Learning time', `${d.learning_minutes || 0} min`, 'book'), stat('Unread alerts', d.unread_notifications, 'bell')),
    d.continue ? el('div', { class: 'card row between' }, el('div', {}, el('h2', {}, 'Continue learning'), el('span', { class: 'muted' }, `${d.continue.title} · ${d.continue.course}`)), link(`/student/lessons/${d.continue.lesson}/`, 'Resume', { class: 'btn btn-primary' })) : null,
    el('div', { class: 'grid cols-2' },
      card('Course progress', d.courses.length ? el('div', { class: 'stack' }, d.courses.map((c) => el('div', {}, el('div', { class: 'row between' }, link(`/student/courses/${c.id}/`, c.title), el('span', { class: 'small' }, `${c.progress}%`)), progressBar(c.progress)))) : emptyState('No courses yet', 'Browse the catalogue to enrol.', link('/student/courses/', 'Browse courses', { class: 'btn btn-primary' }))),
      card('Upcoming assignments', d.upcoming_assignments.length ? el('ul', { class: 'list' }, d.upcoming_assignments.map((a) => el('li', {}, el('span', {}, a.title, el('div', { class: 'small muted' }, a.course)), el('span', { class: 'small' }, fmtDate(a.due_date))))) : el('p', { class: 'muted' }, 'Nothing due. Well done!')),
      card('Upcoming quizzes', d.upcoming_quizzes.length ? el('ul', { class: 'list' }, d.upcoming_quizzes.map((q) => el('li', {}, link('/student/quizzes/', q.title), el('span', { class: 'small muted' }, q.available_until ? `until ${fmtDate(q.available_until)}` : 'open')))) : el('p', { class: 'muted' }, 'No quizzes available.')),
      card('Recent grades', [...d.quiz_results.slice(0, 4).map((r) => ({ t: r.quiz, v: r.percentage != null ? `${r.percentage}% (${r.grade})` : 'Pending' })), ...d.assignment_results.filter((r) => r.marks != null).slice(0, 4).map((r) => ({ t: r.assignment, v: `${r.marks}/${r.max_marks}` }))].length
        ? el('ul', { class: 'list' }, [...d.quiz_results.slice(0, 4).map((r) => ({ t: r.quiz, v: r.percentage != null ? `${r.percentage}% (${r.grade})` : 'Pending' })), ...d.assignment_results.filter((r) => r.marks != null).slice(0, 4).map((r) => ({ t: r.assignment, v: `${r.marks}/${r.max_marks}` }))].map((x) => el('li', {}, x.t, el('b', {}, x.v)))) : el('p', { class: 'muted' }, 'No grades yet.')),
      card('Recommended resources', d.recommended.length ? el('ul', { class: 'list' }, d.recommended.map((r) => el('li', {}, link('/student/library/', r.title), badge(titleCase(r.category))))) : el('p', { class: 'muted' }, 'Resources for your subjects will appear here.'))),
    el('div', { class: 'card row between' }, el('div', {}, el('h2', { style: 'margin-bottom:.2rem' }, 'Share your experience'), el('span', { class: 'muted small' }, 'Tell us how RuralLearn helps your studies or share the platform with friends.')), link('/student/feedback/', 'Give feedback', { class: 'btn btn-primary' })),
    el('div', { class: 'card' }, shareSystemBar({ label: 'Share RuralLearn with your school & community:' })));
}

function teacherView(d) {
  const c = d.counts;
  return el('div', { class: 'stack' }, welcome(),
    el('div', { class: 'stats' }, stat('Courses', c.courses, 'book'), stat('Students', c.students, 'users'), stat('Pending grading', c.pending_grading, 'clipboard'), stat('Assignments', c.assignments, 'file'), stat('Attendance', d.attendance_rate != null ? `${d.attendance_rate}%` : '—', 'check')),
    el('div', { class: 'grid cols-2' }, card('Average course progress', barChart(d.course_progress.map((x) => ({ label: x.label, value: x.value })), { max: 100, unit: '%' })), card('Quiz performance', barChart(d.quiz_performance, { max: 100, unit: '%' })), card('Weakest lessons (lowest completion)', barChart(d.weak_lessons, { max: 100, unit: '%' })),
      card('Recent submissions to grade', d.recent_submissions.length ? el('ul', { class: 'list' }, d.recent_submissions.map((s) => el('li', {}, el('span', {}, s.student, el('div', { class: 'small muted' }, s.assignment)), link('/teacher/assignments/', 'Grade', { class: 'btn btn-sm' })))) : el('p', { class: 'muted' }, 'Nothing waiting. 🎉')),
      card('Quick actions', el('div', { class: 'row' }, link('/teacher/courses/', 'Manage courses', { class: 'btn' }), link('/teacher/assignments/', 'Assignments', { class: 'btn' }), link('/teacher/attendance/', 'Take attendance', { class: 'btn' }), link('/teacher/announcements/', 'Announce', { class: 'btn' }), link('/teacher/feedback/', 'Give feedback', { class: 'btn' })))),
    el('div', { class: 'card' }, shareSystemBar({ label: 'Share RuralLearn with your school & community:' })));
}

function adminView(d) {
  const c = d.counts;
  return el('div', { class: 'stack' }, welcome(),
    el('div', { class: 'stats' }, stat('Students', c.students, 'users'), stat('Teachers', c.teachers, 'school'), stat('Parents', c.parents, 'user'), stat('Courses', c.courses, 'book'), stat('Active this week', c.active_users, 'chart'), stat('Storage used', fmtBytes(d.storage_bytes), 'db')),
    el('div', { class: 'grid cols-2' }, card('Users by role', donutChart(d.users_by_role)), card('Most popular courses', barChart(d.top_courses)),
      card('Recent registrations', el('ul', { class: 'list' }, d.recent_registrations.map((u) => el('li', {}, el('span', {}, u.name, ' ', badge(titleCase(u.role))), el('span', { class: 'small muted' }, fmtDate(u.date)))))),
      card('Recent activity', d.recent_audit.length ? el('ul', { class: 'list' }, d.recent_audit.map((a) => el('li', {}, el('span', {}, el('b', {}, a.action), ' ', a.user), el('span', { class: 'small muted' }, fmtDate(a.date, true))))) : el('p', { class: 'muted' }, 'No activity yet.')),
      card('Quick actions', el('div', { class: 'row' }, link('/admin/users/', 'Manage users', { class: 'btn' }), link('/admin/feedback/', 'User feedback', { class: 'btn' }), link('/admin/reports/', 'Reports', { class: 'btn' }), link('/admin/backups/', 'Backups', { class: 'btn' }), link('/admin/health/', 'System health', { class: 'btn' })))));
}

function parentView(d) {
  const feedbackCard = el('div', { class: 'card row between' },
    el('div', {}, el('h2', { style: 'margin-bottom:.2rem' }, 'Share your experience'), el('span', { class: 'muted small' }, 'Let the school know how RuralLearn helps you follow your child’s learning.')),
    link('/parent/feedback/', 'Give feedback', { class: 'btn btn-primary' }));
  const shareCard = el('div', { class: 'card' }, shareSystemBar({ label: 'Share RuralLearn with your school & community:' }));
  if (!d.children.length) return el('div', { class: 'stack' }, welcome(), emptyState('No linked children', 'Ask the school administrator to link your account to your child.', null, 'users'), feedbackCard, shareCard);
  return el('div', { class: 'stack' }, welcome(), d.children.map((ch) => el('div', { class: 'card slide-up' }, el('h2', {}, ch.student.name),
    el('div', { class: 'grid cols-2' }, el('div', {}, el('h3', {}, 'Courses'), ch.courses.length ? ch.courses.map((c) => el('div', {}, el('div', { class: 'row between' }, c.title, el('span', { class: 'small' }, `${c.progress}%`)), progressBar(c.progress))) : el('p', { class: 'muted' }, 'Not enrolled yet.')),
      el('div', {}, el('h3', {}, 'Attendance'), el('p', {}, ch.attendance.rate != null ? `${ch.attendance.rate}% attended (${ch.attendance.absent} absences)` : 'No records yet.'), el('h3', {}, 'Recent results'),
        el('ul', { class: 'list' }, [...ch.quiz_results.slice(0, 3).map((r) => [r.quiz, r.percentage != null ? `${r.percentage}%` : 'Pending']), ...ch.assignment_results.slice(0, 3).map((r) => [r.assignment, r.marks != null ? `${r.marks}/${r.max_marks}` : titleCase(r.status)])].map(([a, b]) => el('li', {}, a, el('b', {}, b)))))))), feedbackCard, shareCard);
}

export function dashboardPage() {
  const role = currentUser().role; const host = el('div');
  const views = { STUDENT: studentView, TEACHER: teacherView, ADMIN: adminView, PARENT: parentView };
  load(host, () => api.get('/analytics/dashboard/'), views[role]);
  return page('Dashboard', host);
}
export function analyticsPage() {
  const host = el('div'); load(host, () => api.get('/analytics/dashboard/'), currentUser().role === 'ADMIN' ? adminView : teacherView); return page('Analytics', host);
}
