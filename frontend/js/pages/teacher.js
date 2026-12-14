import { api } from '../core/api.js';
import { el, fmtDate, badge, link, titleCase } from '../core/utils.js';
import { icon } from '../core/icons.js';
import { page } from '../core/router.js';
import { crudPage } from '../components/crud.js';
import { dataTable } from '../components/data-table.js';
import { buildForm, onSubmit, submitButton } from '../components/form.js';
import { openModal, confirmDialog } from '../components/modal.js';
import { emptyState, load } from '../components/loading.js';
import { toast, toastError } from '../components/toast.js';
import { progressBar } from '../core/utils.js';

const courseSelect = (required = true) => ({ name: 'course', label: 'Course', type: 'select', required, optionsFrom: { endpoint: '/courses/', value: 'id', label: 'title', params: { mine: 1 } } });

export function teacherCoursesPage(isAdmin = false) {
  const fields = [{ name: 'title', label: 'Title', required: true }, { name: 'description', label: 'Description', type: 'textarea' },
    { name: 'subject', label: 'Subject', type: 'select', optionsFrom: { endpoint: '/subjects/' } },
    ...(isAdmin ? [{ name: 'teacher', label: 'Teacher', type: 'select', optionsFrom: { endpoint: '/teachers/', label: 'full_name' } }] : []),
    { name: 'certificate_enabled', label: 'Issue certificates on completion', type: 'checkbox' }];
  const prefix = isAdmin ? 'admin' : 'teacher';
  return crudPage({ title: 'Courses', endpoint: '/courses/', params: isAdmin ? {} : { mine: 1 }, fields, createLabel: 'New course',
    filters: [{ name: 'status', label: 'All statuses', options: ['DRAFT', 'PUBLISHED', 'ARCHIVED'].map((v) => ({ value: v, label: titleCase(v) })) }],
    columns: [{ key: 'title', label: 'Course', render: (c) => link(`/${prefix}/courses/${c.id}/builder/`, c.title) }, { key: 'status', label: 'Status', render: (c) => badge(titleCase(c.status), c.status === 'PUBLISHED' ? 'success' : 'warning') },
      { key: 'teacher_name', label: 'Teacher' }, { key: 'lesson_count', label: 'Lessons' }, { key: 'enrolled_count', label: 'Students' }],
    rowActions: (c, reload) => [link(`/${prefix}/courses/${c.id}/builder/`, 'Content', { class: 'btn btn-sm' }),
      el('button', { class: 'btn btn-sm', type: 'button', onclick: async () => { try { await api.post(`/courses/${c.id}/${c.status === 'PUBLISHED' ? 'unpublish' : 'publish'}/`); toast(c.status === 'PUBLISHED' ? 'Course unpublished.' : 'Course published.', 'success'); reload(); } catch (e) { toastError(e); } } }, c.status === 'PUBLISHED' ? 'Unpublish' : 'Publish'),
      el('button', { class: 'btn btn-sm', type: 'button', onclick: () => enrollDialog(c, reload) }, icon('users'), 'Enrol')] });
}

function enrollDialog(course, reload) {
  const built = buildForm([{ name: 'class_id', label: 'Enrol a whole class', type: 'select', optionsFrom: { endpoint: '/classes/' } }, { name: 'student_ids', label: 'Or choose students', type: 'multiselect', optionsFrom: { endpoint: '/students/', label: 'full_name' } }]);
  const b = submitButton('Enrol'); built.form.append(b); const m = openModal({ title: `Enrol students in ${course.title}`, body: built.form });
  onSubmit(built, b, async (v) => { const r = await api.post(`/courses/${course.id}/enroll-students/`, { class_id: v.class_id || undefined, student_ids: v.student_ids }); toast(`${r.enrolled} student(s) enrolled.`, 'success'); m.close(); reload(); });
}

export function courseBuilderPage({ id }) {
  const host = el('div');
  const draw = () => load(host, () => api.get(`/courses/${id}/content/`), (d) => {
    const addModule = () => formDialog('Add module', [{ name: 'title', label: 'Title', required: true }, { name: 'description', label: 'Description', type: 'textarea' }, { name: 'order', label: 'Order', type: 'number', min: 0 }], (v) => api.post('/modules/', { ...v, course: Number(id), order: v.order ?? d.modules.length + 1 }));
    return el('div', { class: 'stack' }, el('div', { class: 'page-head' }, el('h1', {}, `Content: ${d.course.title}`), el('div', { class: 'row' }, badge(titleCase(d.course.status), d.course.status === 'PUBLISHED' ? 'success' : 'warning'),
      el('button', { class: 'btn btn-primary', type: 'button', onclick: addModule }, icon('plus'), 'Add module'))),
      d.modules.length ? d.modules.map((m) => el('section', { class: 'card module' }, el('div', { class: 'row between' }, el('h2', {}, m.title), el('div', { class: 'row' },
        el('button', { class: 'btn btn-sm', type: 'button', onclick: () => lessonDialog(m, d.modules) }, icon('plus'), 'Lesson'),
        el('button', { class: 'btn btn-sm btn-danger', type: 'button', 'aria-label': `Delete module ${m.title}`, onclick: () => del(`/modules/${m.id}/`, `module "${m.title}" and its lessons`) }, icon('trash')))),
        m.lessons.length ? m.lessons.map((l) => el('div', { class: 'lesson-link' }, icon(l.kind === 'VIDEO' ? 'video' : 'book'), el('span', {}, l.title, ' ', l.is_published ? null : badge('Hidden', 'warning')), el('span', { class: 'muted small' }, titleCase(l.kind)),
          el('span', { class: 'row', style: 'margin-left:auto' }, el('button', { class: 'btn btn-sm', type: 'button', onclick: () => resourcesDialog(l) }, icon('upload'), 'Files'),
            el('button', { class: 'btn btn-sm btn-danger', type: 'button', 'aria-label': `Delete lesson ${l.title}`, onclick: () => del(`/lessons/${l.id}/`, `lesson "${l.title}"`) }, icon('trash'))))) : el('p', { class: 'muted' }, 'No lessons yet.')))
        : emptyState('No modules yet', 'Add a module, then add lessons and upload videos or PDF notes.', null, 'book'));
  });
  async function del(path, what) { if (await confirmDialog(`Delete ${what}? This cannot be undone.`, { danger: true, confirmLabel: 'Delete' })) { try { await api.del(path); toast('Deleted.', 'success'); draw(); } catch (e) { toastError(e); } } }
  function formDialog(title, fields, submit) {
    const built = buildForm(fields); const b = submitButton('Save'); const err = el('div', { class: 'alert error', hidden: true }); built.form.append(el('div', { class: 'form-actions' }, b), err);
    const m = openModal({ title, body: built.form });
    onSubmit(built, b, async () => { try { await submit(built.values()); } catch (e) { err.hidden = false; throw e; } toast('Saved.', 'success'); m.close(); draw(); }, err);
  }
  function lessonDialog(module, modules) {
    formDialog(`Add lesson to ${module.title}`, [{ name: 'title', label: 'Title', required: true }, { name: 'kind', label: 'Type', type: 'select', required: true, options: ['TEXT', 'VIDEO', 'PDF', 'SLIDES'].map((v) => ({ value: v, label: titleCase(v) })) },
      { name: 'body', label: 'Text content', type: 'textarea' }, { name: 'duration_minutes', label: 'Duration (minutes)', type: 'number', min: 0 }, { name: 'is_required', label: 'Required for completion', type: 'checkbox' }, { name: 'is_published', label: 'Visible to students', type: 'checkbox' }],
      (v) => api.post('/lessons/', { ...v, module: module.id, order: module.lessons.length + 1, duration_minutes: v.duration_minutes || 0 }));
  }
  async function resourcesDialog(lesson) {
    const box = el('div', { class: 'stack' }); const refresh = async () => {
      const rows = await api.list('/resources/', { lesson: lesson.id });
      box.replaceChildren(rows.length ? el('ul', { class: 'list' }, rows.map((r) => el('li', {}, el('span', {}, r.title, ' ', badge(r.kind), r.transcript_status ? badge(`Transcript: ${titleCase(r.transcript_status)}`, r.transcript_status === 'COMPLETED' ? 'success' : 'info') : null),
        el('span', { class: 'row' }, r.kind === 'VIDEO' ? el('button', { class: 'btn btn-sm', type: 'button', onclick: async () => { try { await api.post(`/transcripts/${r.id}/start/`); toast('Transcription queued.', 'success'); refresh(); } catch (e) { toastError(e); } } }, 'Transcribe') : null,
          el('button', { class: 'btn btn-sm btn-danger', type: 'button', 'aria-label': `Delete ${r.title}`, onclick: async () => { await api.del(`/resources/${r.id}/`); refresh(); } }, icon('trash')))))) : el('p', { class: 'muted' }, 'No files yet.'),
        uploadForm());
    };
    function uploadForm() {
      const built = buildForm([{ name: 'title', label: 'Title', required: true }, { name: 'kind', label: 'Type', type: 'select', required: true, options: ['VIDEO', 'PDF', 'SLIDES', 'DOCUMENT', 'IMAGE'].map((v) => ({ value: v, label: titleCase(v) })) },
        { name: 'file', label: 'File (MP4/WebM, PDF, PPTX, DOCX, TXT, images)', type: 'file', required: true }, { name: 'allow_download', label: 'Students may download', type: 'checkbox' }], { allow_download: true });
      const b = submitButton('Upload'); const bar = el('div', { class: 'upload-progress', hidden: true }); const err = el('div', { class: 'alert error', hidden: true }); built.form.append(bar, err, el('div', { class: 'form-actions' }, b));
      onSubmit(built, b, async () => { const v = built.values(); const fd = new FormData(); fd.append('lesson', lesson.id); fd.append('title', v.title); fd.append('kind', v.kind); fd.append('file', v.file); fd.append('allow_download', v.allow_download ? 'true' : 'false');
        bar.hidden = false; const pb = progressBar(0); bar.replaceChildren(pb);
        try { await api.upload('/resources/', fd, { onProgress: (p) => { pb.firstChild.style.width = `${p}%`; } }); } catch (e) { err.hidden = false; throw e; }
        toast('File uploaded.', 'success'); bar.hidden = true; refresh(); draw(); }, err);
      return el('div', {}, el('h3', {}, 'Upload a file'), built.form);
    }
    openModal({ title: `Files for ${lesson.title}`, body: box, wide: true }); refresh();
  }
  draw(); return host;
}

export function assignmentsAdminPage() {
  const fields = [courseSelect(), { name: 'title', label: 'Title', required: true }, { name: 'description', label: 'Description', type: 'textarea' }, { name: 'instructions', label: 'Instructions', type: 'textarea' },
    { name: 'due_date', label: 'Due date', type: 'datetime-local' }, { name: 'max_marks', label: 'Maximum marks', type: 'number', min: 1, required: true }, { name: 'allowed_extensions', label: 'Allowed file types (comma separated)', required: true },
    { name: 'max_file_mb', label: 'Max file size (MB)', type: 'number', min: 1, max: 50, required: true }, { name: 'allow_resubmission', label: 'Allow resubmission', type: 'checkbox' }, { name: 'allow_late', label: 'Accept late submissions', type: 'checkbox' }, { name: 'is_required', label: 'Required for course completion', type: 'checkbox' }, { name: 'is_published', label: 'Published', type: 'checkbox' }];
  return crudPage({ title: 'Assignments', endpoint: '/assignments/', fields, createLabel: 'New assignment', prepare: (p) => ({ ...p, max_marks: String(p.max_marks) }),
    columns: [{ key: 'title', label: 'Assignment' }, { key: 'course_title', label: 'Course' }, { label: 'Due', render: (a) => fmtDate(a.due_date, true) }, { key: 'submission_count', label: 'Submissions' }, { label: 'Status', render: (a) => badge(a.is_published ? 'Published' : 'Draft', a.is_published ? 'success' : 'warning') }],
    rowActions: (a) => [el('button', { class: 'btn btn-sm btn-primary', type: 'button', onclick: () => gradeDialog(a) }, icon('check'), 'Grade')] });
}

function gradeDialog(a) {
  const box = el('div', { class: 'stack' });
  const refresh = () => load(box, () => api.list('/submissions/', { assignment: a.id }), (rows) => rows.length ? dataTable({ rows, columns: [{ label: 'Student', render: (s) => s.student_name }, { label: 'Submitted', render: (s) => fmtDate(s.submitted_at, true) }, { label: 'Status', render: (s) => badge(titleCase(s.status), s.status === 'GRADED' ? 'success' : 'info') },
    { label: 'Marks', render: (s) => (s.marks != null ? `${s.marks}/${s.max_marks}` : '—') }, { label: 'Work', render: (s) => el('span', {}, s.file_url ? el('a', { href: s.file_url }, icon('download'), ' File') : null, s.text_answer ? el('details', {}, el('summary', {}, 'Text'), el('p', { style: 'white-space:pre-wrap' }, s.text_answer)) : null) }],
    actions: (s) => [el('button', { class: 'btn btn-sm', type: 'button', onclick: () => gradeOne(s) }, 'Grade'), s.status === 'GRADED' ? el('button', { class: 'btn btn-sm', type: 'button', onclick: async () => { await api.post(`/submissions/${s.id}/return/`, { feedback: s.feedback }); toast('Returned for revision.', 'success'); refresh(); } }, 'Return') : null] }) : emptyState('No submissions yet'));
  function gradeOne(s) {
    const built = buildForm([{ name: 'marks', label: `Marks (out of ${s.max_marks})`, type: 'number', min: 0, max: Number(s.max_marks), required: true }, { name: 'feedback', label: 'Feedback', type: 'textarea' }], s);
    const b = submitButton('Save grade'); const err = el('div', { class: 'alert error', hidden: true }); built.form.append(el('div', { class: 'form-actions' }, b), err); const m = openModal({ title: `Grade ${s.student_name}`, body: built.form });
    onSubmit(built, b, async (v) => { try { await api.post(`/submissions/${s.id}/grade/`, { marks: String(v.marks), feedback: v.feedback }); } catch (e) { err.hidden = false; throw e; } toast('Grade saved and student notified.', 'success'); m.close(); refresh(); }, err);
  }
  openModal({ title: `Submissions: ${a.title}`, body: box, wide: true }); refresh();
}

const Q_FIELDS = [{ name: 'text', label: 'Question', type: 'textarea', required: true }, { name: 'qtype', label: 'Type', type: 'select', required: true, numeric: false, options: [{ value: 'MCQ', label: 'Multiple choice' }, { value: 'TF', label: 'True / False' }, { value: 'SHORT', label: 'Short answer' }] },
  { name: 'options', label: 'Options (one per line, multiple choice only)', type: 'lines' }, { name: 'correct_answer', label: 'Correct answer (MCQ: exact option text · T/F: true or false · Short: accepted answers separated by |)', required: true },
  { name: 'marks', label: 'Marks', type: 'number', min: 1, required: true }, { name: 'explanation', label: 'Explanation (shown with correct answers)', type: 'textarea' }];

export function quizzesAdminPage() {
  const fields = [courseSelect(), { name: 'title', label: 'Title', required: true }, { name: 'description', label: 'Description', type: 'textarea' }, { name: 'time_limit_minutes', label: 'Time limit (minutes, empty = none)', type: 'number', min: 1 },
    { name: 'max_attempts', label: 'Attempts (0 = unlimited)', type: 'number', min: 0, required: true }, { name: 'pass_percentage', label: 'Pass percentage', type: 'number', min: 0, max: 100, required: true },
    { name: 'shuffle_questions', label: 'Random question order', type: 'checkbox' }, { name: 'question_count', label: 'Random subset size (empty = all)', type: 'number', min: 1 }, { name: 'show_results_immediately', label: 'Show results immediately', type: 'checkbox' },
    { name: 'show_correct_answers', label: 'Show correct answers after submitting', type: 'checkbox' }, { name: 'available_from', label: 'Available from', type: 'datetime-local' }, { name: 'available_until', label: 'Available until', type: 'datetime-local' }, { name: 'is_required', label: 'Required for completion', type: 'checkbox' }, { name: 'is_published', label: 'Published', type: 'checkbox' }];
  return crudPage({ title: 'Quizzes', endpoint: '/quizzes/', fields, createLabel: 'New quiz',
    columns: [{ key: 'title', label: 'Quiz' }, { key: 'course_title', label: 'Course' }, { key: 'question_total', label: 'Questions' }, { label: 'Pass mark', render: (q) => `${q.pass_percentage}%` }, { label: 'Status', render: (q) => badge(q.is_published ? 'Published' : 'Draft', q.is_published ? 'success' : 'warning') }],
    rowActions: (q) => [el('button', { class: 'btn btn-sm btn-primary', type: 'button', onclick: () => questionsDialog(q) }, icon('list'), 'Questions'),
      el('button', { class: 'btn btn-sm', type: 'button', onclick: () => attemptsDialog(q) }, 'Results')] });
}
function attemptsDialog(q) {
  const box = el('div'); openModal({ title: `Results: ${q.title}`, body: box, wide: true });
  load(box, () => api.list('/attempts/', { quiz: q.id }), (rows) => rows.filter((r) => r.submitted_at).length ? dataTable({ rows: rows.filter((r) => r.submitted_at), columns: [{ label: 'Student', render: (r) => r.student_name }, { label: 'Attempt', render: (r) => r.attempt_number }, { label: 'Score', render: (r) => `${r.score}/${r.max_score} (${r.percentage}%)` }, { label: 'Result', render: (r) => badge(r.passed ? 'Passed' : 'Failed', r.passed ? 'success' : 'danger') }, { label: 'Time', render: (r) => `${r.time_taken_seconds}s` }] }) : emptyState('No attempts yet'));
}
function questionsDialog(quiz) {
  const box = el('div', { class: 'stack' });
  const refresh = () => load(box, () => api.get(`/quizzes/${quiz.id}/questions/`), (rows) => el('div', { class: 'stack' }, el('button', { class: 'btn btn-primary', type: 'button', onclick: () => edit() }, icon('plus'), 'Add question'),
    rows.length ? el('ol', { class: 'stack' }, rows.map((r) => el('li', {}, el('div', { class: 'card' }, el('b', {}, r.text), el('div', { class: 'small muted' }, `${titleCase(r.qtype)} · ${r.marks} mark(s) · answer: ${r.correct_answer}`),
      el('div', { class: 'row' }, el('button', { class: 'btn btn-sm', type: 'button', onclick: () => edit(r) }, 'Edit'), el('button', { class: 'btn btn-sm btn-danger', type: 'button', 'aria-label': 'Delete question', onclick: async () => { await api.del(`/questions/${r.id}/`); refresh(); } }, icon('trash')))))) ) : emptyState('No questions yet', 'Add multiple-choice, true/false or short-answer questions.')));
  function edit(row) {
    const built = buildForm(Q_FIELDS, row || { marks: 1, qtype: 'MCQ' }); const b = submitButton('Save question'); const err = el('div', { class: 'alert error', hidden: true }); built.form.append(el('div', { class: 'form-actions' }, b), err);
    const m = openModal({ title: row ? 'Edit question' : 'New question', body: built.form });
    onSubmit(built, b, async (v) => { v.quiz = quiz.id; try { if (row) await api.patch(`/questions/${row.id}/`, v); else await api.post('/questions/', v); } catch (e) { err.hidden = false; throw e; } toast('Question saved.', 'success'); m.close(); refresh(); }, err);
  }
  openModal({ title: `Questions: ${quiz.title}`, body: box, wide: true }); refresh();
}

export function questionBankPage() {
  const fields = [{ name: 'bank_course', label: 'Course', type: 'select', required: true, optionsFrom: { endpoint: '/courses/', value: 'id', label: 'title', params: { mine: 1 } } }, ...Q_FIELDS];
  return crudPage({ title: 'Question bank', endpoint: '/questions/', params: { quiz__isnull: 'true' }, fields, createLabel: 'New bank question',
    columns: [{ key: 'text', label: 'Question' }, { label: 'Type', render: (q) => badge(titleCase(q.qtype)) }, { key: 'marks', label: 'Marks' }],
    rowActions: (q) => [el('button', { class: 'btn btn-sm', type: 'button', onclick: async () => {
      const quizzes = await api.list('/quizzes/'); const built = buildForm([{ name: 'quiz', label: 'Add to quiz', type: 'select', required: true, options: quizzes.map((x) => ({ value: x.id, label: x.title })) }]); const b = submitButton('Copy'); built.form.append(b);
      const m = openModal({ title: 'Copy to quiz', body: built.form }); onSubmit(built, b, async (v) => { await api.post(`/questions/${q.id}/copy-to-quiz/`, { quiz: v.quiz }); toast('Question copied.', 'success'); m.close(); }); } }, 'Use in quiz')] });
}

export function teacherStudentsPage() {
  return crudPage({ title: 'My students', endpoint: '/students/', canCreate: false, canEdit: false, canDelete: false, columns: [{ key: 'full_name', label: 'Name' }, { key: 'email', label: 'Email' }, { label: 'Last login', render: (u) => fmtDate(u.last_login) }] });
}

export function attendancePageTeacher() {
  const host = el('div', { class: 'stack' });
  const startForm = buildForm([courseSelect(), { name: 'date', label: 'Date', type: 'date', required: true }, { name: 'topic', label: 'Topic (optional)' }], { date: new Date().toISOString().slice(0, 10) });
  const go = submitButton('Load class list'); startForm.form.append(go);
  onSubmit(startForm, go, async (v) => {
    const rows = await api.get(`/courses/${v.course}/students/`); const active = rows.filter((r) => r.status !== 'DROPPED');
    if (!active.length) return toast('No students are enrolled in this course.', 'info');
    const statuses = {}; const list = el('div', { class: 'table-wrap' }, el('table', {}, el('thead', {}, el('tr', {}, el('th', {}, 'Student'), el('th', {}, 'Status'), el('th', {}, 'Note'))),
      el('tbody', {}, active.map((r) => { statuses[r.student] = { status: 'PRESENT', note: '' }; return el('tr', {}, el('td', { 'data-label': 'Student' }, r.student_name),
        el('td', { 'data-label': 'Status' }, el('select', { 'aria-label': `Status for ${r.student_name}`, onchange: (e) => { statuses[r.student].status = e.target.value; } }, ['PRESENT', 'ABSENT', 'LATE'].map((s) => el('option', { value: s }, titleCase(s))))),
        el('td', { 'data-label': 'Note' }, el('input', { type: 'text', maxlength: 200, 'aria-label': `Note for ${r.student_name}`, oninput: (e) => { statuses[r.student].note = e.target.value; } }))); }))));
    const save = el('button', { class: 'btn btn-primary', type: 'button', onclick: async () => { save.disabled = true; try { await api.post('/attendance/sessions/', { course: v.course, date: v.date, topic: v.topic, entries: Object.entries(statuses).map(([student, s]) => ({ student: Number(student), ...s })) }); toast('Attendance saved.', 'success'); sessions(); list.remove(); save.remove(); } catch (e) { toastError(e); save.disabled = false; } } }, 'Save attendance');
    host.querySelector('.roll')?.remove(); host.append(el('div', { class: 'roll stack' }, el('h2', {}, 'Mark attendance'), list, save));
  });
  const past = el('div'); const sessions = () => load(past, () => api.list('/attendance/sessions/'), (rows) => rows.length ? dataTable({ rows, columns: [{ label: 'Date', render: (s) => fmtDate(s.date) }, { label: 'Course', render: (s) => s.course_title }, { label: 'Topic', render: (s) => s.topic || '—' },
    { label: 'Present', render: (s) => s.records.filter((r) => r.status !== 'ABSENT').length }, { label: 'Absent', render: (s) => s.records.filter((r) => r.status === 'ABSENT').length }] }) : emptyState('No sessions recorded yet', '', null, 'check'));
  sessions(); host.append(el('div', { class: 'card' }, el('h2', {}, 'New attendance session'), startForm.form), el('h2', {}, 'Recorded sessions'), past);
  return page('Attendance', host);
}

export function classroomTeacherFields() { return [courseSelect(), { name: 'title', label: 'Title', required: true }]; }
