import { api } from '../core/api.js';
import { currentUser } from '../core/auth.js';
import { el, fmtDate, fmtTime, badge, link, progressBar, titleCase } from '../core/utils.js';
import { icon } from '../core/icons.js';
import { page } from '../core/router.js';
import { dataTable } from '../components/data-table.js';
import { buildForm, onSubmit, submitButton } from '../components/form.js';
import { openModal } from '../components/modal.js';
import { emptyState, load, skeleton } from '../components/loading.js';
import { toast, toastError } from '../components/toast.js';
import { sendOrQueue } from '../pwa/offline.js';
import { barChart } from '../charts/charts.js';

export function coursesPage() {
  const host = el('div'); let tab = 'mine';
  const tabs = el('div', { class: 'row', role: 'tablist' });
  const search = el('input', { type: 'search', placeholder: 'Search courses…', 'aria-label': 'Search courses' });
  async function draw() {
    tabs.replaceChildren(...[['mine', 'My courses'], ['all', 'Browse catalogue']].map(([k, l]) => el('button', { class: `btn ${tab === k ? 'btn-primary' : ''}`, role: 'tab', 'aria-selected': String(tab === k), type: 'button', onclick: () => { tab = k; draw(); } }, l)));
    host.replaceChildren(skeleton());
    try {
      const rows = await api.list('/courses/', { mine: tab === 'mine' ? 1 : '', search: search.value, status: 'PUBLISHED' });
      host.replaceChildren(rows.length ? el('div', { class: 'grid cols-auto' }, rows.map(courseCard)) : emptyState(tab === 'mine' ? 'You have not enrolled in any course yet' : 'No courses available yet.', tab === 'mine' ? 'Browse the catalogue and enrol to start learning.' : '', null, 'book'));
    } catch (e) { toastError(e); }
  }
  function courseCard(c) {
    const enrolled = c.is_enrolled;
    return el('article', { class: 'card hoverable course-card slide-up' }, el('h3', {}, link(`/student/courses/${c.id}/`, c.title)), el('p', { class: 'muted small' }, c.description.slice(0, 120)),
      el('div', { class: 'meta' }, c.subject_name ? badge(c.subject_name) : null, badge(`${c.lesson_count} lessons`), c.teacher_name ? badge(c.teacher_name) : null),
      enrolled ? [progressBar(c.progress), el('div', { class: 'row between', style: 'margin-top:.6rem' }, el('span', { class: 'small' }, `${c.progress}% complete`), link(`/student/courses/${c.id}/`, c.progress ? 'Continue' : 'Start', { class: 'btn btn-sm btn-primary' }))]
        : el('button', { class: 'btn btn-primary', type: 'button', onclick: async (ev) => { ev.target.disabled = true; try { await api.post(`/courses/${c.id}/enroll/`); toast('Enrolled successfully.', 'success'); tab = 'mine'; draw(); } catch (e) { toastError(e); ev.target.disabled = false; } } }, 'Enrol'));
  }
  search.addEventListener('input', () => { clearTimeout(search._t); search._t = setTimeout(draw, 300); });
  draw(); return page('Courses', el('div', { class: 'toolbar' }, search), tabs, host);
}

export function courseDetailPage({ id }) {
  const host = el('div');
  load(host, () => api.get(`/courses/${id}/content/`), (d) => el('div', { class: 'stack' },
    el('div', { class: 'card' }, el('h1', {}, d.course.title), el('p', {}, d.course.description), d.enrollment ? [progressBar(d.enrollment.completion_percentage), el('p', { class: 'small muted' }, `${d.enrollment.completion_percentage}% complete · ${titleCase(d.enrollment.status)}`)] : null),
    d.modules.length ? d.modules.map((m) => el('section', { class: 'card module' }, el('h2', {}, m.title), m.description ? el('p', { class: 'muted' }, m.description) : null,
      m.lessons.length ? m.lessons.map((l) => el('a', { class: 'lesson-link', href: `/student/lessons/${l.id}/`, 'data-link': '' }, l.completed ? el('span', { class: 'done' }, icon('check')) : icon(l.kind === 'VIDEO' ? 'video' : 'book'), el('span', {}, l.title), el('span', { class: 'muted small' }, `${titleCase(l.kind)}${l.duration_minutes ? ` · ${l.duration_minutes} min` : ''}`))) : el('p', { class: 'muted' }, 'No lessons yet.')))
      : emptyState('No modules yet', 'Your teacher has not added content to this course.')));
  return host;
}

export function lessonPage({ id }) {
  const host = el('div');
  load(host, () => api.get(`/lessons/${id}/`), (lesson) => {
    const done = el('button', { class: 'btn btn-primary', type: 'button', disabled: lesson.completed }, lesson.completed ? 'Completed ✓' : 'Mark as complete');
    done.addEventListener('click', async () => { done.disabled = true; try { await sendOrQueue(`/lessons/${id}/complete/`, {}); done.textContent = 'Completed ✓'; toast('Lesson completed. Nice work!', 'success'); } catch (e) { done.disabled = false; toastError(e); } });
    const root = el('div', { class: 'stack' }, el('div', { class: 'page-head' }, el('h1', {}, lesson.title), el('div', { class: 'row' }, link(`/student/courses/${lesson.course}/`, 'Back to course', { class: 'btn' }), done)),
      lesson.body ? el('div', { class: 'card', style: 'white-space:pre-wrap' }, lesson.body) : null);
    for (const r of lesson.resources) root.append(resourceView(r, lesson));
    if (!lesson.body && !lesson.resources.length) root.append(emptyState('No content in this lesson yet'));
    return root;
  });
  return host;
}

function resourceView(r, lesson) {
  const box = el('section', { class: 'card player' }, el('h2', {}, r.title));
  if (r.kind === 'VIDEO') {
    const video = el('video', { controls: true, preload: 'metadata', playsinline: true, src: r.stream_url, 'aria-label': r.title }, r.transcript_status === 'COMPLETED' ? el('track', { kind: 'captions', src: `/files/resources/${r.id}/captions.vtt`, srclang: 'en', label: 'Captions', default: true }) : null);
    video.addEventListener('loadedmetadata', () => { if (lesson.video_position && lesson.video_position < video.duration - 5) video.currentTime = lesson.video_position; });
    let last = 0; let watched = 0; let prevT = null;
    const save = () => { if (video.duration) { const w = Math.round(watched); watched = 0; sendOrQueue(`/lessons/${lesson.id}/progress/`, { position: video.currentTime, duration: video.duration, watched: w }).catch(() => {}); } };
    video.addEventListener('timeupdate', () => { if (prevT !== null && !video.paused) { const d = video.currentTime - prevT; if (d > 0 && d < 2) watched += d; } prevT = video.currentTime; if (Date.now() - last > 10000) { last = Date.now(); save(); } });
    video.addEventListener('pause', save); video.addEventListener('ended', save);
    const speed = el('select', { 'aria-label': 'Playback speed', onchange: (e) => { video.playbackRate = Number(e.target.value); } }, [0.75, 1, 1.25, 1.5, 2].map((s) => el('option', { value: s, selected: s === 1 }, `${s}×`)));
    box.append(video, el('div', { class: 'toolbar', style: 'margin-top:.75rem' }, el('label', {}, 'Speed ', speed), r.download_url ? el('a', { class: 'btn btn-sm', href: r.download_url }, icon('download'), 'Download') : null));
    box.append(transcriptPanel(r, video));
  } else if (r.kind === 'PDF' || r.stream_url) {
    if (r.kind === 'PDF') box.append(el('iframe', { src: r.stream_url, title: r.title, loading: 'lazy' }));
    else if (r.kind === 'IMAGE') box.append(el('img', { src: r.stream_url, alt: r.title, loading: 'lazy' }));
    box.append(el('div', { class: 'toolbar', style: 'margin-top:.75rem' }, el('a', { class: 'btn btn-sm', href: r.stream_url, target: '_blank', rel: 'noopener' }, 'Open in new tab'), r.download_url ? el('a', { class: 'btn btn-sm', href: r.download_url }, icon('download'), 'Download') : null));
  }
  return box;
}

function transcriptPanel(r, video) {
  const out = el('div'); const box = el('div', { style: 'margin-top:1rem' });
  if (!r.transcript_status) { box.append(el('p', { class: 'muted small' }, 'No transcript for this video.')); return box; }
  if (r.transcript_status !== 'COMPLETED') { box.append(el('p', { class: 'muted small' }, `Transcript status: ${titleCase(r.transcript_status)}`)); return box; }
  const input = el('input', { type: 'search', placeholder: 'Search the transcript…', 'aria-label': 'Search transcript', style: 'min-height:44px;padding:.4rem .7rem;width:100%' });
  input.addEventListener('input', () => { clearTimeout(input._t); input._t = setTimeout(async () => {
    if (input.value.trim().length < 2) return out.replaceChildren();
    try { const d = await api.get(`/transcripts/${r.id}/search/`, { q: input.value.trim() });
      out.replaceChildren(d.results.length ? d.results.map((s) => el('button', { class: 'transcript-hit', type: 'button', onclick: () => { video.currentTime = s.start; video.play().catch(() => {}); video.scrollIntoView({ behavior: 'smooth', block: 'center' }); } }, el('b', {}, fmtTime(s.start)), el('span', {}, s.text))) : el('p', { class: 'muted small' }, 'No matches.')); } catch (e) { out.replaceChildren(el('p', { class: 'error' }, e.message)); } }, 300); });
  box.append(el('h3', {}, 'Search transcript'), input, out); return box;
}

export function assignmentsPage() {
  const host = el('div');
  const draw = () => load(host, () => api.list('/assignments/'), (rows) => rows.length ? dataTable({ rows, columns: [
    { label: 'Assignment', render: (a) => el('span', {}, el('b', {}, a.title), el('div', { class: 'small muted' }, a.course_title)) }, { label: 'Due', render: (a) => fmtDate(a.due_date, true) }, { label: 'Marks', render: (a) => a.max_marks },
    { label: 'Status', render: (a) => a.my_submission ? badge(titleCase(a.my_submission.status), a.my_submission.status === 'GRADED' ? 'success' : 'info') : badge('Not submitted', 'warning') },
    { label: 'Grade', render: (a) => (a.my_submission && a.my_submission.marks != null ? `${a.my_submission.marks}/${a.max_marks}` : '—') }],
    actions: (a) => [el('button', { class: 'btn btn-sm btn-primary', type: 'button', onclick: () => openSubmit(a) }, a.my_submission ? 'View / resubmit' : 'Open & submit')] }) : emptyState('No assignments yet', 'Assignments from your courses will appear here.', null, 'clipboard'));
  function openSubmit(a) {
    const built = buildForm([{ name: 'file', label: `File (${a.allowed_extensions}, up to ${a.max_file_mb} MB)`, type: 'file' }, { name: 'text_answer', label: 'Or type your answer', type: 'textarea' }]);
    const btn = submitButton('Submit assignment'); const bar = el('div', { class: 'upload-progress', hidden: true }); const err = el('div', { class: 'alert error', hidden: true });
    built.form.append(bar, err, el('div', { class: 'form-actions' }, btn));
    const sub = a.my_submission;
    const m = openModal({ title: a.title, body: el('div', {}, el('p', { style: 'white-space:pre-wrap' }, a.description), a.instructions ? el('p', { class: 'muted', style: 'white-space:pre-wrap' }, a.instructions) : null,
      sub && sub.feedback ? el('div', { class: 'alert' }, el('b', {}, 'Feedback: '), sub.feedback) : null, built.form) });
    onSubmit(built, btn, async () => { const v = built.values(); const fd = new FormData(); if (v.file) fd.append('file', v.file); if (v.text_answer) fd.append('text_answer', v.text_answer);
      bar.hidden = false; const fill = progressBar(0); bar.replaceChildren(fill);
      try { await api.upload(`/assignments/${a.id}/submit/`, fd, { onProgress: (p) => { fill.firstChild.style.width = `${p}%`; } }); } catch (e) { err.hidden = false; throw e; }
      toast('Assignment submitted successfully.', 'success'); m.close(); draw(); }, err);
  }
  draw(); return page('Assignments', host);
}

function dailyChallengePanel() {
  const wrap = el('section', { class: 'card stack daily-ai-card' });
  const stage = el('div', { class: 'stack' });

  function renderRunner(c, refreshMeta) {
    if (c.completed_at) {
      stage.replaceChildren(el('div', { class: 'stack slide-up' },
        el('div', { class: 'alert success row between' },
          el('span', {}, el('b', {}, `Daily Challenge Complete: ${c.score}/${c.max_score} (${Math.round(c.percentage)}%)`),
            c.points_awarded ? ` · +${c.points_awarded} pts` : '', c.streak != null ? ` · ${c.streak}-day streak` : ''),
          el('span', { class: 'small muted' }, `${c.course_title} · ${c.department} · ${c.academic_year}`)),
        ...c.questions.map((q, i) => el('div', { class: 'card' },
          el('div', { class: 'row between', style: 'margin-bottom:.4rem' },
            el('b', {}, `${i + 1}. ${q.text}`),
            badge(q.is_correct ? 'Correct' : 'Incorrect', q.is_correct ? 'success' : 'danger')),
          el('p', { class: 'small', style: 'margin-bottom:.25rem' }, 'Your answer: ', el('b', {}, q.given_answer || '(blank)')),
          !q.is_correct ? el('p', { class: 'small muted', style: 'margin-bottom:.25rem' }, 'Correct answer: ', el('b', {}, q.correct_answer)) : null,
          q.explanation ? el('p', { class: 'small muted', style: 'margin:0' }, q.explanation) : null))));
      return;
    }

    const answers = {};
    const counter = el('span', { class: 'badge info' }, `0 / ${c.questions.length} answered`);
    const updateCounter = () => {
      const n = Object.values(answers).filter((v) => String(v || '').trim()).length;
      counter.textContent = `${n} / ${c.questions.length} answered`;
    };
    const fields = c.questions.map((q, i) => el('fieldset', { class: 'card quiz-q' },
      el('legend', {}, `${i + 1}. ${q.text}`),
      ...(q.options || []).map((opt) => {
        const val = q.qtype === 'TF' ? String(opt).toLowerCase() : opt;
        return el('label', { class: 'opt' },
          el('input', { type: 'radio', name: `dq-${c.id}-${q.id}`, value: val, onchange: (e) => { answers[String(q.id)] = e.target.value; updateCounter(); } }),
          opt);
      })));
    const submitBtn = el('button', {
      class: 'btn btn-primary',
      type: 'button',
      onclick: async () => {
        submitBtn.disabled = true; submitBtn.textContent = 'Grading…';
        try {
          const graded = await api.post(`/ai/daily-quiz/${c.id}/submit/`, { answers });
          toast(`Scored ${graded.score}/${graded.max_score}!${graded.points_awarded ? ` +${graded.points_awarded} pts` : ''}`, 'success');
          renderRunner(graded, refreshMeta);
          refreshMeta();
        } catch (e) { submitBtn.disabled = false; submitBtn.textContent = 'Submit Daily Challenge'; toastError(e); }
      },
    }, 'Submit Daily Challenge');

    stage.replaceChildren(el('div', { class: 'stack slide-up' },
      el('div', { class: 'row between' },
        el('div', { class: 'row' }, badge(`${c.course_title}`), badge(c.department), c.academic_year ? badge(c.academic_year) : null),
        counter),
      ...fields,
      el('div', { class: 'row' }, submitBtn, el('button', { class: 'btn', type: 'button', onclick: () => stage.replaceChildren() }, 'Close'))));
  }

  function draw() {
    load(wrap, () => api.get('/ai/daily-quiz/'), (meta) => {
      const courseSel = el('select', { 'aria-label': 'Course' },
        el('option', { value: '' }, 'General / All courses'),
        ...meta.courses.map((c) => el('option', { value: c.id }, `${c.is_enrolled ? '★ ' : ''}${c.title}`)));
      const deptSel = el('select', { 'aria-label': 'Department or subject' },
        el('option', { value: '' }, 'General department'),
        ...meta.departments.map((d) => el('option', { value: d.id }, d.name)));
      const yearSel = el('select', { 'aria-label': 'Academic year' },
        ...meta.years.map((y) => el('option', { value: y }, y)));

      courseSel.addEventListener('change', () => {
        const picked = meta.courses.find((c) => String(c.id) === courseSel.value);
        if (picked && picked.subject) deptSel.value = String(picked.subject);
      });

      const genBtn = el('button', {
        class: 'btn btn-primary',
        type: 'button',
        onclick: async () => {
          if (!courseSel.value && !deptSel.value) {
            toast('Please select a course or department/subject first.', 'warning');
            return;
          }
          genBtn.disabled = true; genBtn.textContent = 'Generating 5 AI questions…';
          try {
            const payload = {
              course: courseSel.value ? Number(courseSel.value) : null,
              subject: deptSel.value ? Number(deptSel.value) : null,
              academic_year: yearSel.value || '',
            };
            const challenge = await api.post('/ai/daily-quiz/generate/', payload);
            renderRunner(challenge, draw);
          } catch (e) { toastError(e); }
          finally { genBtn.disabled = false; genBtn.textContent = "Start Today's 5-Question Challenge"; }
        },
      }, "Start Today's 5-Question Challenge");

      const recent = [...meta.today_challenges, ...meta.history.filter((h) => !meta.today_challenges.some((t) => t.id === h.id))].slice(0, 6);
      const historyBox = recent.length ? el('div', { class: 'stack' },
        el('h3', { style: 'margin:0' }, 'Today & Recent AI Challenges'),
        el('ul', { class: 'list' }, recent.map((c) => el('li', {},
          el('span', {}, el('b', {}, c.course_title), ` · ${c.department}`, c.academic_year ? ` · ${c.academic_year}` : '',
            el('div', { class: 'small muted' }, fmtDate(c.challenge_date), c.completed_at ? ` · ${c.score}/${c.max_score} (${Math.round(c.percentage)}%)` : ' · In progress')),
          el('button', { class: 'btn btn-sm', type: 'button', onclick: () => renderRunner(c, draw) }, c.completed_at ? 'Review' : 'Continue'))))) : null;

      return el('div', { class: 'stack' },
        el('div', { class: 'row between' },
          el('div', {},
            el('div', { class: 'row' }, icon('bot'), el('h2', { style: 'margin:0' }, 'Daily 5-Question AI Quiz Challenge')),
            el('p', { class: 'muted small', style: 'margin:.25rem 0 0' }, `Powered by ${meta.provider} (${meta.model}). Pick a course, department, and academic year.`)),
          el('div', { class: 'row' },
            badge(`${meta.streak} day streak`, meta.streak ? 'success' : ''),
            badge(`${meta.completed_today} done today`, 'info'),
            badge(meta.ai_available ? `Ollama ready` : 'Ollama offline', meta.ai_available ? 'success' : 'warning'))),
        !meta.ai_available ? el('div', { class: 'alert warning small' }, 'Local Ollama AI is currently offline. Start Ollama on the school server to generate new daily challenges.') : null,
        el('div', { class: 'daily-ai-grid' },
          el('div', { class: 'field', style: 'margin:0' }, el('label', {}, 'Course'), courseSel),
          el('div', { class: 'field', style: 'margin:0' }, el('label', {}, 'Department / Subject'), deptSel),
          el('div', { class: 'field', style: 'margin:0' }, el('label', {}, 'Year / Level'), yearSel)),
        el('div', { class: 'row' }, genBtn),
        stage,
        historyBox);
    });
  }
  draw();
  return wrap;
}

export function quizzesPage() {
  const host = el('div');
  load(host, () => api.list('/quizzes/'), (rows) => rows.length ? dataTable({ rows, columns: [
    { label: 'Quiz', render: (q) => el('span', {}, el('b', {}, q.title), el('div', { class: 'small muted' }, q.course_title)) }, { label: 'Questions', render: (q) => q.question_total },
    { label: 'Time limit', render: (q) => (q.time_limit_minutes ? `${q.time_limit_minutes} min` : 'None') }, { label: 'Attempts', render: (q) => `${q.attempts_used}/${q.max_attempts || '∞'}` },
    { label: 'Best score', render: (q) => (q.best_percentage != null ? `${Math.round(q.best_percentage)}%` : '—') }],
    actions: (q) => [link(`/student/quizzes/${q.id}/take/`, q.attempts_used ? 'Retry' : 'Start', { class: 'btn btn-sm btn-primary' })] }) : emptyState('No quizzes available', 'Quizzes will appear when your teachers publish them.', null, 'file'));
  return page('Quizzes', dailyChallengePanel(), el('h2', { style: 'margin:.5rem 0 0' }, 'Course Quizzes'), host);
}

export function takeQuizPage({ id }) {
  const host = el('div');
  const intro = el('div', { class: 'card stack' }, el('h1', {}, 'Start quiz'), el('p', {}, 'Once you start, the timer (if any) runs on the server. Answer every question, then submit.'),
    el('button', { class: 'btn btn-primary', type: 'button', onclick: begin }, 'Begin'));
  host.append(intro);
  async function begin(ev) {
    ev.target.disabled = true;
    try { const data = await api.post(`/quizzes/${id}/start/`, {}); run(data); } catch (e) { toastError(e); ev.target.disabled = false; }
  }
  function run(data) {
    const answers = {}; let submitted = false; const timer = el('div', { class: 'badge info timer', role: 'timer' });
    const fields = data.questions.map((q, i) => {
      const body = q.qtype === 'SHORT' ? el('input', { type: 'text', 'aria-label': `Answer to question ${i + 1}`, maxlength: 500, style: 'width:100%;min-height:46px;padding:.5rem', oninput: (e) => { answers[q.id] = e.target.value; } })
        : q.options.map((o) => el('label', { class: 'opt' }, el('input', { type: 'radio', name: `q${q.id}`, value: q.qtype === 'TF' ? o.toLowerCase() : o, onchange: (e) => { answers[q.id] = e.target.value; } }), o));
      return el('fieldset', { class: 'card quiz-q' }, el('legend', {}, `${i + 1}. ${q.text}`, ' ', el('span', { class: 'muted small' }, `(${q.marks} mark${q.marks > 1 ? 's' : ''})`)), body);
    });
    async function submit() {
      if (submitted) return; submitted = true; clearInterval(tick); sendBtn.disabled = true;
      try { const res = await api.post(`/attempts/${data.attempt}/submit/`, { answers }); showResult(res); } catch (e) { submitted = false; sendBtn.disabled = false; toastError(e); }
    }
    const sendBtn = el('button', { class: 'btn btn-primary', type: 'button', onclick: submit }, 'Submit quiz');
    let tick = null;
    if (data.time_limit_minutes) {
      const end = new Date(data.started_at).getTime() + data.time_limit_minutes * 60000;
      const paint = () => { const left = Math.max(0, Math.round((end - Date.now()) / 1000)); timer.textContent = `Time left ${fmtTime(left)}`; if (left <= 0) { toast('Time is up. Submitting your answers.', 'warning'); submit(); } };
      paint(); tick = setInterval(paint, 1000);
    }
    host.replaceChildren(el('h1', {}, 'Quiz'), timer, ...fields, el('div', { class: 'form-actions' }, sendBtn));
  }
  function showResult(res) {
    const hidden = res.percentage === null;
    host.replaceChildren(el('div', { class: 'card stack center' }, el('h1', {}, 'Quiz submitted'),
      hidden ? el('p', {}, 'Your teacher will release the results later.') : [el('p', { style: 'font-size:2rem;font-weight:800' }, `${res.score}/${res.max_score} (${res.percentage}%)`), el('p', {}, res.passed ? badge(`Passed · Grade ${res.grade}`, 'success') : badge(`Not passed · Grade ${res.grade}`, 'danger'))],
      el('div', { class: 'row', style: 'justify-content:center' }, link('/student/results/', 'View all results', { class: 'btn' }), link('/student/quizzes/', 'Back to quizzes', { class: 'btn btn-primary' }))));
  }
  return host;
}

export function resultsPage() {
  const host = el('div');
  load(host, () => api.list('/attempts/', { ordering: '-started_at' }), (rows) => rows.length ? dataTable({ rows: rows.filter((r) => r.submitted_at), columns: [{ label: 'Quiz', render: (r) => r.quiz_title }, { label: 'Attempt', render: (r) => r.attempt_number },
    { label: 'Score', render: (r) => (r.percentage != null ? `${r.score}/${r.max_score} (${r.percentage}%)` : 'Pending') }, { label: 'Grade', render: (r) => r.grade || '—' },
    { label: 'Result', render: (r) => (r.passed == null ? '—' : badge(r.passed ? 'Passed' : 'Failed', r.passed ? 'success' : 'danger')) }, { label: 'Date', render: (r) => fmtDate(r.submitted_at, true) }],
    actions: (r) => (r.visible ? [el('button', { class: 'btn btn-sm', type: 'button', onclick: () => review(r) }, 'Review')] : []) }) : emptyState('No results yet', 'Take a quiz to see your results here.'));
  async function review(r) {
    try { const rows = await api.get(`/attempts/${r.id}/review/`);
      openModal({ title: `${r.quiz_title} · attempt ${r.attempt_number}`, wide: true, body: el('div', { class: 'stack' }, rows.map((a) => el('div', { class: 'card' }, el('b', {}, a.text), el('p', {}, 'Your answer: ', a.answer || '(blank)', ' ', badge(a.is_correct ? 'Correct' : 'Incorrect', a.is_correct ? 'success' : 'danger')),
        a.correct_answer ? el('p', { class: 'muted' }, 'Correct answer: ', a.correct_answer) : null, a.explanation ? el('p', { class: 'small' }, a.explanation) : null))) }); } catch (e) { toastError(e); }
  }
  return page('Results', host);
}

export function progressPage() {
  const host = el('div');
  load(host, () => api.list('/courses/', { mine: 1 }), (rows) => rows.length ? el('div', { class: 'grid cols-2' }, el('div', { class: 'card' }, el('h2', {}, 'Course completion'), barChart(rows.map((c) => ({ label: c.title, value: c.progress })), { max: 100, unit: '%' })),
    el('div', { class: 'card' }, el('h2', {}, 'Details'), rows.map((c) => el('div', { style: 'margin-bottom:1rem' }, el('div', { class: 'row between' }, link(`/student/courses/${c.id}/`, c.title), badge(titleCase(c.enrollment_status || ''))), progressBar(c.progress))))) : emptyState('No progress to show', 'Enrol in a course to start tracking your progress.', null, 'chart'));
  return page('My progress', host);
}

export function attendancePage() {
  const host = el('div');
  load(host, () => api.get('/attendance/mine/'), (d) => el('div', { class: 'stack' }, el('div', { class: 'stats' }, [['Present', d.summary.present], ['Late', d.summary.late], ['Absent', d.summary.absent], ['Rate', d.summary.rate != null ? `${d.summary.rate}%` : '—']].map(([l, v]) => el('div', { class: 'card stat-card' }, el('div', {}, el('b', {}, v), el('span', {}, l))))),
    d.records.length ? dataTable({ rows: d.records, columns: [{ label: 'Date', render: (r) => fmtDate(r.date) }, { label: 'Course', render: (r) => r.course_title }, { label: 'Status', render: (r) => badge(titleCase(r.status), r.status === 'ABSENT' ? 'danger' : r.status === 'LATE' ? 'warning' : 'success') }, { label: 'Note', render: (r) => r.note || '—' }] }) : emptyState('No attendance records yet')));
  return page('Attendance', host);
}

const DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];
export function timetablePage() {
  const host = el('div');
  load(host, () => api.list('/timetable/'), (rows) => rows.length ? el('div', { class: 'stack' }, DAYS.map((d, i) => { const day = rows.filter((r) => r.weekday === i); return day.length ? el('section', { class: 'card' }, el('h2', {}, d), el('ul', { class: 'list' }, day.map((r) => el('li', {}, el('span', {}, el('b', {}, r.course_title), el('div', { class: 'small muted' }, `${r.class_name}${r.room ? ` · ${r.room}` : ''}${r.teacher_name ? ` · ${r.teacher_name}` : ''}`)), el('span', {}, `${r.start_time.slice(0, 5)}–${r.end_time.slice(0, 5)}`))))) : null; })) : emptyState('No timetable entries yet', '', null, 'calendar'));
  return page('Timetable', host);
}

const BADGE_ART = (earned) => { const NS = 'http://www.w3.org/2000/svg'; const s = document.createElementNS(NS, 'svg'); s.setAttribute('viewBox', '0 0 64 64'); s.setAttribute('aria-hidden', 'true');
  s.innerHTML = '<circle cx="32" cy="28" r="20" fill="currentColor" opacity=".18"/><circle cx="32" cy="28" r="14" fill="none" stroke="currentColor" stroke-width="4"/><path d="M22 46l-4 14 14-7 14 7-4-14" fill="none" stroke="currentColor" stroke-width="4" stroke-linejoin="round"/>'; s.style.color = earned ? 'var(--color-accent)' : 'var(--color-muted)'; return s; };
export function achievementsPage() {
  const host = el('div');
  load(host, async () => ({ me: await api.get('/gamification/me/'), board: await api.get('/gamification/leaderboard/') }), ({ me, board }) => el('div', { class: 'stack' },
    el('div', { class: 'stats' }, el('div', { class: 'card stat-card' }, el('div', {}, el('b', {}, me.points), el('span', {}, 'Points'))), el('div', { class: 'card stat-card' }, el('div', {}, el('b', {}, me.rank ? `#${me.rank}` : '—'), el('span', {}, 'Rank')))),
    el('div', { class: 'card' }, el('h2', {}, 'Badges'), el('div', { class: 'grid cols-auto' }, me.badges.map((b) => el('div', { class: `badge-art ${b.earned ? '' : 'locked'}` }, BADGE_ART(b.earned), el('b', {}, b.name), el('span', { class: 'small muted' }, b.description), b.earned ? badge('Earned', 'success') : badge('Locked'))))),
    el('div', { class: 'grid cols-2' }, el('div', { class: 'card' }, el('h2', {}, 'Leaderboard'), board.length ? el('ol', { class: 'list', role: 'list' }, board.map((r) => el('li', {}, el('span', {}, `#${r.rank} ${r.name}`), el('b', {}, `${r.points} pts`)))) : el('p', { class: 'muted' }, 'No points yet.')),
      el('div', { class: 'card' }, el('h2', {}, 'Recent activity'), me.history.length ? el('ul', { class: 'list' }, me.history.map((h) => el('li', {}, titleCase(h.reason), el('b', {}, `+${h.points}`)))) : el('p', { class: 'muted' }, 'Complete lessons and quizzes to earn points.')))));
  return page('Achievements', host);
}

export function certificatesPage() {
  const host = el('div');
  load(host, () => api.list('/certificates/'), (rows) => rows.length ? el('div', { class: 'grid cols-auto' }, rows.map((c) => el('div', { class: 'card' }, icon('award'), el('h3', {}, c.course_title), el('p', { class: 'small muted' }, `ID ${c.certificate_id} · ${fmtDate(c.issued_at)}`),
    el('div', { class: 'row' }, el('button', { class: 'btn btn-sm btn-primary', type: 'button', onclick: () => api.download(`/certificates/${c.id}/pdf/`, `certificate-${c.certificate_id}.pdf`).catch(toastError) }, icon('download'), 'Download PDF'),
      el('a', { class: 'btn btn-sm', href: `/verify-certificate/${c.certificate_id}/`, target: '_blank', rel: 'noopener' }, 'Verify'))))) : emptyState('No certificates yet', 'Complete a course to earn your certificate.', null, 'award'));
  return page('Certificates', host);
}

export function studyCompanionPage() {
  const status = el('div'); const chat = el('div', { class: 'msgs card', style: 'min-height:240px;max-height:55dvh', 'aria-live': 'polite' });
  const select = el('select', { 'aria-label': 'Course', style: 'min-height:44px' });
  api.list('/courses/', { mine: 1 }).then((rows) => select.replaceChildren(...rows.map((c) => el('option', { value: c.id }, c.title)))).catch(() => {});
  api.get('/ai/status/').then((s) => status.replaceChildren(s.available && s.enabled ? el('span', { class: 'badge success' }, `Local AI ready (${s.model})`) : el('div', { class: 'alert warning' }, 'Local AI Study Companion is currently unavailable.'))).catch(() => {});
  const built = buildForm([{ name: 'question', label: 'Ask about your course material', required: true }]); const btn = submitButton('Ask'); built.form.append(btn);
  onSubmit(built, btn, async (v) => {
    if (!select.value) return toast('Enrol in a course first.', 'info');
    chat.append(el('div', { class: 'bubble mine' }, v.question)); const wait = el('div', { class: 'bubble' }, 'Thinking…'); chat.append(wait);
    try { const r = await api.post('/ai/ask/', { course: Number(select.value), question: v.question }); wait.replaceChildren(r.answer, r.sources.length ? el('small', {}, 'Sources: ', r.sources.join(', ')) : null); built.inputs.question.input.value = ''; }
    catch (e) { wait.replaceChildren(el('span', { class: 'error' }, e.status === 503 ? 'Local AI Study Companion is currently unavailable.' : e.message)); }
    chat.scrollTop = chat.scrollHeight;
  });
  return page('Study Companion', status, el('p', { class: 'muted' }, 'Answers come only from the materials of your own courses and run on the school server. Nothing is sent to the Internet.'), el('label', {}, 'Course ', select), chat, built.form);
}
