import { api } from '../core/api.js';
import { el, fmtDate, fmtBytes, badge, titleCase } from '../core/utils.js';
import { icon } from '../core/icons.js';
import { page } from '../core/router.js';
import { crudPage } from '../components/crud.js';
import { dataTable } from '../components/data-table.js';
import { buildForm, onSubmit, submitButton } from '../components/form.js';
import { openModal, confirmDialog } from '../components/modal.js';
import { emptyState, load } from '../components/loading.js';
import { toast, toastError } from '../components/toast.js';
import { paginator } from '../components/pagination.js';

const ROLES = ['ADMIN', 'TEACHER', 'STUDENT', 'PARENT'].map((v) => ({ value: v, label: titleCase(v) }));
export function usersPage(role = '') {
  const fields = [{ name: 'username', label: 'Username', required: true }, { name: 'email', label: 'Email', type: 'email', required: true }, { name: 'first_name', label: 'First name', required: true }, { name: 'last_name', label: 'Last name', required: true },
    { name: 'role', label: 'Role', type: 'select', required: true, options: ROLES, numeric: false }, { name: 'phone', label: 'Phone' }, { name: 'password', label: 'Password (leave blank to keep)', type: 'password', autocomplete: 'new-password' }, { name: 'is_active', label: 'Account active', type: 'checkbox' }];
  const createFields = fields.map((f) => (f.name === 'password' ? { ...f, label: 'Password', required: true } : f));
  return crudPage({ title: role ? `${titleCase(role)}s` : 'Users', endpoint: '/users/', params: role ? { role } : {}, defaults: role ? { role, is_active: true } : { is_active: true }, fields: createFields, editFields: fields, createLabel: 'Add user', canDelete: true,
    prepare: (p) => { if (!p.password) delete p.password; return p; },
    filters: [...(role ? [] : [{ name: 'role', label: 'All roles', options: ROLES }]), { name: 'is_active', label: 'Any status', options: [{ value: 'true', label: 'Active' }, { value: 'false', label: 'Disabled' }] }],
    columns: [{ key: 'full_name', label: 'Name' }, { key: 'email', label: 'Email' }, { label: 'Role', render: (u) => badge(titleCase(u.role)) }, { label: 'Status', render: (u) => badge(u.is_active ? 'Active' : 'Disabled', u.is_active ? 'success' : 'danger') }, { label: 'Last login', render: (u) => fmtDate(u.last_login) }],
    rowActions: (u, reload) => [el('button', { class: 'btn btn-sm', type: 'button', onclick: async () => { try { await api.post(`/users/${u.id}/${u.is_active ? 'deactivate' : 'activate'}/`); toast(u.is_active ? 'User disabled.' : 'User activated.', 'success'); reload(); } catch (e) { toastError(e); } } }, u.is_active ? 'Disable' : 'Enable'),
      el('button', { class: 'btn btn-sm', type: 'button', onclick: () => { const b = buildForm([{ name: 'password', label: 'New password', type: 'password', required: true, minLength: 8 }]); const s = submitButton('Reset password'); b.form.append(s); const m = openModal({ title: `Reset password for ${u.username}`, body: b.form }); onSubmit(b, s, async (v) => { await api.post(`/users/${u.id}/reset-password/`, v); toast('Password reset.', 'success'); m.close(); }); } }, 'Reset password')] });
}
export const parentLinksPage = () => crudPage({ title: 'Parent–child links', endpoint: '/parent-links/', createLabel: 'Link parent to student', canEdit: false, searchable: false,
  fields: [{ name: 'parent', label: 'Parent', type: 'select', required: true, optionsFrom: { endpoint: '/parents/', label: 'full_name' } }, { name: 'student', label: 'Student', type: 'select', required: true, optionsFrom: { endpoint: '/students/', label: 'full_name' } }, { name: 'relationship', label: 'Relationship' }],
  columns: [{ key: 'parent_name', label: 'Parent' }, { key: 'student_name', label: 'Student' }, { key: 'relationship', label: 'Relationship' }] });
export const subjectsPage = () => crudPage({ title: 'Subjects', endpoint: '/subjects/', createLabel: 'Add subject', fields: [{ name: 'name', label: 'Name', required: true }, { name: 'code', label: 'Code', required: true }, { name: 'description', label: 'Description', type: 'textarea' }], columns: [{ key: 'name', label: 'Subject' }, { key: 'code', label: 'Code' }] });
export const classesPage = () => crudPage({ title: 'Classes', endpoint: '/classes/', createLabel: 'Add class',
  fields: [{ name: 'name', label: 'Name', required: true }, { name: 'academic_year', label: 'Academic year' }, { name: 'class_teacher', label: 'Class teacher', type: 'select', optionsFrom: { endpoint: '/teachers/', label: 'full_name' } }, { name: 'students', label: 'Students (hold Ctrl/Cmd to select several)', type: 'multiselect', optionsFrom: { endpoint: '/students/', label: 'full_name', params: { page_size: 200 } } }],
  columns: [{ key: 'name', label: 'Class' }, { key: 'academic_year', label: 'Year' }, { key: 'class_teacher_name', label: 'Teacher' }, { key: 'student_count', label: 'Students' }] });
export const timetablePageAdmin = () => crudPage({ title: 'Timetable', endpoint: '/timetable/', createLabel: 'Add entry', searchable: false,
  fields: [{ name: 'school_class', label: 'Class', type: 'select', required: true, optionsFrom: { endpoint: '/classes/' } }, { name: 'course', label: 'Course', type: 'select', required: true, optionsFrom: { endpoint: '/courses/', label: 'title' } },
    { name: 'teacher', label: 'Teacher', type: 'select', optionsFrom: { endpoint: '/teachers/', label: 'full_name' } }, { name: 'room', label: 'Room' }, { name: 'weekday', label: 'Day', type: 'select', required: true, options: ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'].map((l, i) => ({ value: i, label: l })) },
    { name: 'start_time', label: 'Start', type: 'time', required: true }, { name: 'end_time', label: 'End', type: 'time', required: true }],
  columns: [{ key: 'weekday_name', label: 'Day' }, { label: 'Time', render: (r) => `${r.start_time.slice(0, 5)}–${r.end_time.slice(0, 5)}` }, { key: 'course_title', label: 'Course' }, { key: 'class_name', label: 'Class' }, { key: 'room', label: 'Room' }] });
export function assessmentsOverviewPage() { return page('Assessments', el('div', { class: 'grid cols-2' }, el('div', { class: 'card' }, el('h2', {}, 'Quizzes'), el('a', { class: 'btn', href: '/admin/quizzes/', 'data-link': '' }, 'Manage quizzes')), el('div', { class: 'card' }, el('h2', {}, 'Assignments'), el('a', { class: 'btn', href: '/admin/assignments/', 'data-link': '' }, 'Manage assignments')))); }

export function auditLogsPage() {
  return crudPage({ title: 'Audit logs', endpoint: '/audit-logs/', canCreate: false, canEdit: false, canDelete: false, pageSize: 30,
    columns: [{ label: 'When', render: (r) => fmtDate(r.created_at, true) }, { key: 'username', label: 'User' }, { label: 'Action', render: (r) => badge(r.action) }, { key: 'resource', label: 'Resource' }, { label: 'IP', render: (r) => r.ip_address || '—' }] });
}

export function backupsPage() {
  const host = el('div'); const draw = () => load(host, () => api.list('/system/backups/'), (rows) => el('div', { class: 'stack' },
    el('div', { class: 'row' }, el('button', { class: 'btn btn-primary', type: 'button', onclick: async (e) => { e.target.disabled = true; try { await api.post('/system/backups/create_backup/', {}); toast('Backup created.', 'success'); } catch (er) { toastError(er); } draw(); } }, icon('db'), 'Create backup now')),
    el('p', { class: 'muted small' }, 'Backups are stored on the server and are never exposed to students. Restoring replaces all current data and takes a safety backup first.'),
    rows.length ? dataTable({ rows, columns: [{ label: 'Created', render: (r) => fmtDate(r.created_at, true) }, { key: 'filename', label: 'File' }, { label: 'Size', render: (r) => fmtBytes(r.size_bytes) }, { label: 'Status', render: (r) => badge(titleCase(r.status), r.status === 'COMPLETED' ? 'success' : 'danger') }, { label: 'By', render: (r) => r.created_by_name || '—' }, { label: 'Note', render: (r) => r.note || '—' }],
      actions: (r) => (r.status === 'COMPLETED' ? [el('button', { class: 'btn btn-sm btn-danger', type: 'button', onclick: async () => { if (await confirmDialog(`Restore ${r.filename}? Current data will be replaced.`, { danger: true, confirmLabel: 'Restore', title: 'Restore backup' })) { try { const d = await api.post(`/system/backups/${r.id}/restore/`, { confirm: true }); toast(d.message, 'success', 9000); } catch (e) { toastError(e); } } } }, 'Restore')] : []) }) : emptyState('No backups yet', 'Create your first backup.', null, 'db')));
  draw(); return page('Backups', host);
}

export function healthPage() {
  const host = el('div'); const kv = (rows) => el('dl', { class: 'kv' }, rows.flatMap(([k, v]) => [el('dt', {}, k), el('dd', {}, v)]));
  load(host, () => api.get('/system/health/'), (h) => el('div', { class: 'grid cols-2' },
    el('div', { class: 'card' }, el('h2', {}, 'Application'), kv([['Version', h.version], ['Python', h.python], ['Django', h.django], ['Platform', h.platform]])),
    el('div', { class: 'card' }, el('h2', {}, 'Database'), kv([['Engine', h.database.engine], ['Status', badge(h.database.ok ? 'OK' : 'Down', h.database.ok ? 'success' : 'danger')]])),
    el('div', { class: 'card' }, el('h2', {}, 'Storage'), kv([['Media used', fmtBytes(h.storage.media_bytes)], ['Disk free', `${fmtBytes(h.storage.disk_free)} of ${fmtBytes(h.storage.disk_total)}`]])),
    el('div', { class: 'card' }, el('h2', {}, 'Local AI'), kv([['Status', badge(h.ai.available ? 'Available' : 'Unavailable', h.ai.available ? 'success' : 'warning')], ['Model', h.ai.model], ['Installed', h.ai.installed_models.join(', ') || '—']])),
    el('div', { class: 'card' }, el('h2', {}, 'Transcription'), kv([['Whisper engine', badge(h.transcription.engine_installed ? 'Installed' : 'Not installed', h.transcription.engine_installed ? 'success' : 'warning')], ['Worker', h.transcription.worker]])),
    el('div', { class: 'card' }, el('h2', {}, 'Real-time'), kv([['WebSocket layer', h.websocket.channel_layer], ['Background worker', h.background_worker]]))));
  return page('System health', host);
}

export function systemSettingsPage() {
  const host = el('div');
  load(host, () => api.get('/system/settings/'), ({ version, settings: s }) => {
    const text = [['institution_name', 'Institution name'], ['contact_email', 'Contact email'], ['contact_phone', 'Contact phone'], ['contact_address', 'Address'], ['academic_year', 'Academic year'], ['certificate_authority', 'Certificate signatory'], ['ai_model', 'AI model (blank = server default)'], ['whisper_model', 'Whisper model']];
    const fields = [...text.map(([name, label]) => ({ name, label })), { name: 'max_upload_mb_document', label: 'Max document upload (MB)', type: 'number', min: 1 }, { name: 'max_upload_mb_video', label: 'Max video upload (MB)', type: 'number', min: 1 },
      ...[['allow_registration', 'Allow self-registration'], ['certificates_enabled', 'Issue certificates'], ['ai_enabled', 'Enable local AI Study Companion'], ['transcription_enabled', 'Enable video transcription']].map(([name, label]) => ({ name, label, type: 'checkbox' }))];
    const built = buildForm(fields, s); const b = submitButton('Save settings'); const err = el('div', { class: 'alert error', hidden: true });
    const scale = el('div', { class: 'stack' }); const rows = s.grading_scale.map((r) => ({ ...r }));
    const drawScale = () => scale.replaceChildren(...rows.map((r, i) => el('div', { class: 'row' }, el('label', {}, 'Letter ', el('input', { value: r.letter, size: 3, maxlength: 3, onchange: (e) => { r.letter = e.target.value; } })), el('label', {}, 'Minimum % ', el('input', { type: 'number', min: 0, max: 100, value: r.min, onchange: (e) => { r.min = Number(e.target.value); } })),
      el('button', { class: 'btn btn-sm btn-danger', type: 'button', 'aria-label': 'Remove grade', onclick: () => { rows.splice(i, 1); drawScale(); } }, icon('trash')))), el('button', { class: 'btn btn-sm', type: 'button', onclick: () => { rows.push({ letter: '', min: 0 }); drawScale(); } }, icon('plus'), 'Add grade'));
    drawScale(); built.form.append(el('h2', {}, 'Grading scale'), scale, el('div', { class: 'form-actions' }, b), err);
    onSubmit(built, b, async (v) => { try { await api.put('/system/settings/', { settings: { ...v, grading_scale: rows.filter((r) => r.letter) } }); } catch (e) { err.hidden = false; throw e; } toast('Settings saved.', 'success'); }, err);
    return el('div', { class: 'card' }, el('p', { class: 'muted' }, `RuralLearn version ${version}`), built.form);
  });
  return page('System settings', host);
}

export function feedbackModerationPage() {
  const state = { status: '', role: '', search: '' };
  const host = el('div');
  const stars = (n) => el('span', { class: 'rating-stars', 'aria-label': `${n} out of 5 stars` }, '★'.repeat(n) + '☆'.repeat(5 - n));
  const draw = () => load(host, () => api.list('/feedback/', { status: state.status, role: state.role, search: state.search }), (rows) => rows.length
    ? el('div', { class: 'stack' }, rows.map((f) => el('article', { class: 'card feedback-card' },
      el('div', { class: 'row between' },
        el('div', { class: 'row' }, el('b', {}, f.user_name), badge(titleCase(f.role)), stars(f.rating),
          badge(f.status === 'PUBLISHED' ? 'Published' : 'Removed', f.status === 'PUBLISHED' ? 'success' : 'danger')),
        el('span', { class: 'small muted' }, fmtDate(f.created_at, true))),
      el('p', { style: 'white-space:pre-wrap;margin:.6rem 0' }, f.message),
      f.removed_reason ? el('div', { class: 'alert warning small', style: 'margin-bottom:.6rem' }, 'Removal reason: ', f.removed_reason, f.moderated_by_name ? ` (by ${f.moderated_by_name})` : '') : null,
      el('div', { class: 'row' },
        f.status === 'PUBLISHED'
          ? el('button', {
            class: 'btn btn-sm btn-danger',
            type: 'button',
            onclick: () => {
              const b = buildForm([{ name: 'reason', label: 'Reason for removing from homepage (e.g. biased or unfair)', required: true }], { reason: 'Removed by administrator (biased or unconstructive content).' });
              const s = submitButton('Remove feedback'); b.form.append(s);
              const m = openModal({ title: `Remove feedback from ${f.user_name}`, body: b.form });
              onSubmit(b, s, async (v) => { await api.post(`/feedback/${f.id}/remove/`, v); toast('Feedback removed from homepage.', 'success'); m.close(); draw(); });
            },
          }, icon('alert'), 'Remove (biased)')
          : el('button', {
            class: 'btn btn-sm btn-primary',
            type: 'button',
            onclick: async () => { await api.post(`/feedback/${f.id}/restore/`); toast('Feedback restored to homepage.', 'success'); draw(); },
          }, icon('check'), 'Restore'),
        el('button', {
          class: 'btn btn-sm',
          type: 'button',
          onclick: async () => {
            if (await confirmDialog(`Permanently delete feedback from ${f.user_name}?`, { danger: true, confirmLabel: 'Delete' })) {
              await api.del(`/feedback/${f.id}/`); toast('Feedback deleted.', 'success'); draw();
            }
          },
        }, icon('trash'), 'Delete')))))
    : emptyState('No user feedback found', 'Feedback from students, parents, and teachers will appear here.', null, 'star'));

  const search = el('input', { type: 'search', placeholder: 'Search feedback or user…', 'aria-label': 'Search feedback', oninput: (e) => { clearTimeout(search._t); search._t = setTimeout(() => { state.search = e.target.value; draw(); }, 250); } });
  const statusSel = el('select', { 'aria-label': 'Filter by status', onchange: (e) => { state.status = e.target.value; draw(); } },
    el('option', { value: '' }, 'All statuses'), el('option', { value: 'PUBLISHED' }, 'Published'), el('option', { value: 'REMOVED' }, 'Removed'));
  const roleSel = el('select', { 'aria-label': 'Filter by role', onchange: (e) => { state.role = e.target.value; draw(); } },
    el('option', { value: '' }, 'All roles'), el('option', { value: 'STUDENT' }, 'Students'), el('option', { value: 'PARENT' }, 'Parents'), el('option', { value: 'TEACHER' }, 'Teachers'));

  draw();
  return page('User feedback control', el('p', { class: 'muted' }, 'Review real experiences from students, parents, and teachers. Remove biased or inappropriate feedback from the public homepage, or restore it at any time.'),
    el('div', { class: 'toolbar' }, search, statusSel, roleSel), host);
}
