/** Pages used by several roles: announcements, messages, notifications, library, forum, settings. */
import { api, tokens } from '../core/api.js';
import { currentUser, logout } from '../core/auth.js';
import { el, fmtDate, fmtBytes, badge, titleCase, link } from '../core/utils.js';
import { icon } from '../core/icons.js';
import { page } from '../core/router.js';
import { crudPage } from '../components/crud.js';
import { buildForm, onSubmit, submitButton } from '../components/form.js';
import { openModal, confirmDialog } from '../components/modal.js';
import { emptyState, load, skeleton } from '../components/loading.js';
import { toast, toastError } from '../components/toast.js';
import { getTheme, setTheme } from '../core/theme.js';
import { shareSystemBar } from '../components/shell.js';

const isStaff = () => ['ADMIN', 'TEACHER'].includes(currentUser().role);

export function announcementsPage() {
  const staff = isStaff();
  const fields = [{ name: 'title', label: 'Title', required: true }, { name: 'body', label: 'Message', type: 'textarea', required: true },
    { name: 'course', label: 'Course (leave empty for everyone)', type: 'select', optionsFrom: { endpoint: '/courses/', value: 'id', label: 'title', params: { mine: 1 } }, required: currentUser().role === 'TEACHER' },
    { name: 'audience', label: 'Audience', type: 'select', required: true, options: ['ALL', 'STUDENTS', 'TEACHERS', 'PARENTS'].map((v) => ({ value: v, label: titleCase(v) })) },
    { name: 'pinned', label: 'Pin to top', type: 'checkbox' }];
  return crudPage({ title: 'Announcements', endpoint: '/announcements/', canCreate: staff, canEdit: staff, canDelete: staff, createLabel: 'New announcement', fields,
    columns: [{ key: 'title', label: 'Title', render: (r) => el('span', {}, r.pinned ? icon('alert') : null, ' ', el('b', {}, r.title), el('div', { class: 'small muted' }, r.body.slice(0, 160))) },
      { key: 'course_title', label: 'Course', render: (r) => r.course_title || 'Everyone' }, { key: 'author_name', label: 'From' }, { key: 'created_at', label: 'Date', render: (r) => fmtDate(r.created_at) }],
    emptyText: 'No announcements yet.' });
}

export function notificationsPage() {
  const host = el('div');
  const render = (rows) => el('div', { class: 'stack' }, el('button', { class: 'btn', type: 'button', onclick: async () => { await api.post('/notifications/mark-all-read/'); toast('All marked as read.', 'success'); load(host, fetchRows, render); } }, 'Mark all as read'),
    rows.length ? el('ul', { class: 'card list' }, rows.map((n) => el('li', {}, el('span', {}, n.is_read ? null : badge('New', 'info'), ' ', el('b', {}, n.title), el('div', { class: 'small muted' }, n.body)), el('span', { class: 'small muted' }, fmtDate(n.created_at, true))))) : emptyState('No notifications', 'You are all caught up.', null, 'bell'));
  const fetchRows = () => api.list('/notifications/');
  load(host, fetchRows, render);
  return page('Notifications', host);
}

export function messagesPage() {
  const me = currentUser(); let partner = null; let timer = null;
  const convos = el('div', { class: 'card convos' }); const thread = el('div', { class: 'card thread' });
  const msgs = el('div', { class: 'msgs', 'aria-live': 'polite' });
  async function loadConvos() {
    try {
      const rows = await api.get('/messages/conversations/');
      convos.replaceChildren(el('button', { class: 'btn btn-primary btn-sm', type: 'button', onclick: newChat }, icon('plus'), 'New message'), rows.length ? rows.map((c) => el('button', { class: 'convo', type: 'button', 'aria-current': partner && partner.id === c.user ? 'true' : 'false', onclick: () => open({ id: c.user, name: c.name }) },
        el('b', {}, c.name), c.unread ? ' ' : '', c.unread ? badge(String(c.unread), 'danger') : null, el('div', { class: 'small muted' }, c.last_message))) : el('p', { class: 'muted small' }, 'No conversations yet.'));
    } catch (e) { convos.replaceChildren(el('p', { class: 'error' }, e.message)); }
  }
  async function newChat() {
    let contacts = []; try { contacts = await api.get('/messages/contacts/'); } catch (e) { return toastError(e); }
    if (!contacts.length) return toast('You have no contacts available yet.', 'info');
    const built = buildForm([{ name: 'to', label: 'Send to', type: 'select', required: true, options: contacts.map((c) => ({ value: c.id, label: `${c.name} (${titleCase(c.role)})` })) }]);
    const go = submitButton('Start chat'); built.form.append(go); const m = openModal({ title: 'New message', body: built.form });
    built.form.addEventListener('submit', (e) => { e.preventDefault(); const id = Number(built.values().to); const c = contacts.find((x) => x.id === id); m.close(); open({ id, name: c.name }); });
  }
  async function refresh() {
    if (!partner) return;
    try {
      const data = await api.get('/messages/', { with: partner.id, page_size: 100 });
      msgs.replaceChildren(...[...data.results].reverse().map((m) => el('div', { class: `bubble ${m.mine ? 'mine' : ''}` }, el('small', {}, m.mine ? 'You' : m.sender_name, ' · ', fmtDate(m.created_at, true)), m.body,
        m.attachment_url ? el('div', {}, el('a', { href: m.attachment_url }, icon('file'), ' Attachment')) : null)));
      msgs.scrollTop = msgs.scrollHeight; await api.post('/messages/mark-read/', { with: partner.id });
    } catch { /* polling will retry */ }
  }
  function open(p) {
    partner = p; clearInterval(timer); timer = setInterval(() => { if (!document.body.contains(thread)) clearInterval(timer); else refresh(); }, 15000);
    const built = buildForm([{ name: 'body', label: 'Message', type: 'textarea', required: true }, { name: 'attachment', label: 'Attachment (optional)', type: 'file' }]);
    const send = submitButton('Send'); built.form.append(send);
    onSubmit(built, send, async () => { const fd = new FormData(); fd.append('recipient', partner.id); const v = built.values(); fd.append('body', v.body); if (v.attachment) fd.append('attachment', v.attachment);
      await api.upload('/messages/', fd); built.inputs.body.input.value = ''; built.inputs.attachment.input.value = ''; refresh(); loadConvos(); });
    thread.replaceChildren(el('h2', {}, `Chat with ${p.name}`), msgs, built.form); refresh(); loadConvos();
  }
  thread.append(el('p', { class: 'muted' }, 'Select a conversation or start a new message.'));
  loadConvos(); void me;
  return page('Messages', el('div', { class: 'chat' }, convos, thread));
}

const CATS = [['EBOOK', 'E-books'], ['NOTES', 'Notes'], ['PAST_PAPER', 'Past papers'], ['VIDEO', 'Videos'], ['DOWNLOAD', 'Downloads'], ['RESOURCE', 'Resources']];
export function libraryPage() {
  const staff = isStaff();
  const fields = [{ name: 'title', label: 'Title', required: true }, { name: 'category', label: 'Category', type: 'select', required: true, options: CATS.map(([v, l]) => ({ value: v, label: l })) },
    { name: 'subject', label: 'Subject', type: 'select', optionsFrom: { endpoint: '/subjects/' } }, { name: 'author', label: 'Author' }, { name: 'year', label: 'Year', type: 'number', min: 1900, max: 2100 },
    { name: 'description', label: 'Description', type: 'textarea' }, { name: 'allow_download', label: 'Allow download', type: 'checkbox' }, { name: 'file', label: 'File', type: 'file', required: true }];
  return crudPage({ title: 'Digital Library', endpoint: '/library/', canCreate: staff, canEdit: false, canDelete: staff, createLabel: 'Upload resource', fields, wide: false,
    filters: [{ name: 'category', label: 'All categories', options: CATS.map(([v, l]) => ({ value: v, label: l })) }],
    columns: [{ key: 'title', label: 'Title', render: (r) => el('span', {}, el('b', {}, r.title), el('div', { class: 'small muted' }, r.description)) }, { key: 'category', label: 'Category', render: (r) => badge(titleCase(r.category)) },
      { key: 'subject_name', label: 'Subject' }, { key: 'author', label: 'Author' }, { key: 'year', label: 'Year' }],
    rowActions: (r) => [el('a', { class: 'btn btn-sm', href: r.view_url, target: '_blank', rel: 'noopener' }, icon('play'), 'Open'), r.download_url ? el('a', { class: 'btn btn-sm', href: r.download_url }, icon('download'), 'Download') : null],
    emptyText: 'No library resources yet.' });
}

export function forumPage() {
  const me = currentUser(); const root = el('div', { class: 'stack' });
  async function showThreads() {
    root.replaceChildren(skeleton());
    try {
      const [cats, threads] = await Promise.all([api.list('/forum/categories/'), api.list('/forum/threads/')]);
      const newThread = () => {
        if (!cats.length) return toast('An administrator must create a discussion category first.', 'info');
        const built = buildForm([{ name: 'category', label: 'Category', type: 'select', required: true, options: cats.map((c) => ({ value: c.id, label: c.name })) }, { name: 'title', label: 'Title', required: true }, { name: 'first_post', label: 'Your message', type: 'textarea', required: true }]);
        const b = submitButton('Post'); built.form.append(b); const m = openModal({ title: 'New discussion', body: built.form });
        onSubmit(built, b, async (p) => { await api.post('/forum/threads/', p); m.close(); toast('Discussion created.', 'success'); showThreads(); });
      };
      root.replaceChildren(el('div', { class: 'page-head' }, el('h1', {}, 'Discussions'), el('div', { class: 'row' }, ['ADMIN', 'TEACHER'].includes(me.role) ? link(`/${me.role.toLowerCase()}/moderation/`, 'Moderation', { class: 'btn' }) : null, me.role === 'ADMIN' ? el('button', { class: 'btn', type: 'button', onclick: addCategory }, 'Add category') : null,
        el('button', { class: 'btn btn-primary', type: 'button', onclick: newThread }, icon('plus'), 'New discussion'))),
        threads.length ? el('ul', { class: 'card list' }, threads.map((t) => el('li', {}, el('button', { class: 'btn btn-ghost', type: 'button', onclick: () => showThread(t) }, t.locked ? icon('alert') : null, el('b', {}, t.title)),
          el('span', { class: 'small muted' }, `${t.post_count} posts · ${t.author_name} · ${fmtDate(t.created_at)}`)))) : emptyState('No discussions yet', 'Start the first conversation.', null, 'chat'));
    } catch (e) { root.replaceChildren(el('div', { class: 'alert error' }, e.message)); }
  }
  function addCategory() {
    const built = buildForm([{ name: 'name', label: 'Name', required: true }, { name: 'description', label: 'Description' }]); const b = submitButton('Create'); built.form.append(b);
    const m = openModal({ title: 'New category', body: built.form }); onSubmit(built, b, async (p) => { await api.post('/forum/categories/', p); m.close(); showThreads(); });
  }
  async function showThread(t) {
    root.replaceChildren(skeleton());
    try {
      const posts = await api.list('/forum/posts/', { thread: t.id }); const mod = ['ADMIN', 'TEACHER'].includes(me.role);
      const built = buildForm([{ name: 'body', label: 'Reply', type: 'textarea', required: true }]); const b = submitButton('Reply'); built.form.append(b);
      onSubmit(built, b, async (p) => { await api.post('/forum/posts/', { thread: t.id, body: p.body }); showThread(t); });
      root.replaceChildren(el('div', { class: 'page-head' }, el('h1', {}, t.title), el('div', { class: 'row' }, el('button', { class: 'btn', type: 'button', onclick: showThreads }, 'Back'),
        mod ? el('button', { class: 'btn', type: 'button', onclick: async () => { const r = await api.post(`/forum/threads/${t.id}/lock/`); toast(r.locked ? 'Discussion locked.' : 'Discussion unlocked.', 'success'); t.locked = r.locked; showThread(t); } }, t.locked ? 'Unlock' : 'Lock') : null)),
        ...posts.map((p) => el('article', { class: 'card' }, el('div', { class: 'row between' }, el('b', {}, p.author_name, ' ', badge(titleCase(p.author_role))), el('span', { class: 'small muted' }, fmtDate(p.created_at, true))),
          el('p', { style: 'white-space:pre-wrap' }, p.body), el('div', { class: 'row' },
            el('button', { class: 'btn btn-sm', type: 'button', 'aria-pressed': String(p.liked), onclick: async () => { await api.post(`/forum/posts/${p.id}/like/`); showThread(t); } }, `Like (${p.like_count})`),
            el('button', { class: 'btn btn-sm', type: 'button', onclick: () => reportPost(p) }, 'Report'),
            mod || p.author === me.id ? el('button', { class: 'btn btn-sm btn-danger', type: 'button', onclick: async () => { if (await confirmDialog('Delete this post?', { danger: true, confirmLabel: 'Delete' })) { await api.del(`/forum/posts/${p.id}/`); showThread(t); } } }, icon('trash')) : null))),
        t.locked && !mod ? el('div', { class: 'alert warning' }, 'This discussion is locked.') : el('div', { class: 'card' }, built.form));
    } catch (e) { root.replaceChildren(el('div', { class: 'alert error' }, e.message)); }
  }
  function reportPost(p) {
    const built = buildForm([{ name: 'reason', label: 'What is wrong with this post?', required: true }]); const b = submitButton('Send report'); built.form.append(b);
    const m = openModal({ title: 'Report post', body: built.form }); onSubmit(built, b, async (v) => { await api.post(`/forum/posts/${p.id}/report/`, v); m.close(); toast('Thank you. A moderator will review it.', 'success'); });
  }
  showThreads(); return root;
}

export function moderationPage() {
  const host = el('div'); const fetchRows = () => api.list('/forum/reports/', { resolved: 'false' });
  const render = (rows) => rows.length ? el('div', { class: 'stack' }, rows.map((r) => el('div', { class: 'card' }, el('p', {}, el('b', {}, r.reporter_name), ' reported: ', r.reason), el('blockquote', { class: 'muted' }, r.post_body),
    el('div', { class: 'row' }, el('button', { class: 'btn btn-sm', type: 'button', onclick: async () => { await api.post(`/forum/reports/${r.id}/resolve/`); load(host, fetchRows, render); } }, 'Mark resolved'),
      el('button', { class: 'btn btn-sm btn-danger', type: 'button', onclick: async () => { if (await confirmDialog('Delete the reported post?', { danger: true, confirmLabel: 'Delete' })) { await api.del(`/forum/posts/${r.post}/`); load(host, fetchRows, render); } } }, 'Delete post'))))) : emptyState('No open reports', 'The community looks healthy.', null, 'shield');
  load(host, fetchRows, render); return page('Moderation queue', host);
}

export function feedbackPage() {
  const me = currentUser();
  const appreciationHost = el('div');
  const historyHost = el('div');
  const err = el('div', { class: 'alert error', hidden: true });
  const ratingOpts = [5, 4, 3, 2, 1].map((n) => ({
    value: n,
    label: `${'★'.repeat(n)}${'☆'.repeat(5 - n)} (${n}/5 — ${['Needs improvement', 'Fair', 'Good', 'Very good', 'Excellent'][n - 1]})`,
  }));
  const built = buildForm([
    { name: 'rating', label: 'How would you rate your experience with RuralLearn?', type: 'select', required: true, options: ratingOpts },
    { name: 'message', label: 'Share your experience', type: 'textarea', required: true, minLength: 10, hint: 'Your honest feedback may appear on the homepage under "What people say".' },
  ], { rating: 5, message: '' });
  const submitBtn = submitButton('Submit feedback');
  built.form.append(el('div', { class: 'form-actions' }, submitBtn), err);

  const stars = (n) => el('span', { class: 'rating-stars', 'aria-label': `${n} out of 5 stars` }, '★'.repeat(n) + '☆'.repeat(5 - n));

  const drawHistory = () => load(historyHost, () => api.list('/feedback/'), (rows) => rows.length
    ? el('div', { class: 'stack' }, rows.map((f) => el('article', { class: 'card feedback-card' },
      el('div', { class: 'row between' },
        el('div', { class: 'row' }, stars(f.rating), badge(f.status === 'PUBLISHED' ? 'Visible on homepage' : 'Removed by admin', f.status === 'PUBLISHED' ? 'success' : 'danger')),
        el('span', { class: 'small muted' }, fmtDate(f.created_at, true))),
      el('p', { style: 'white-space:pre-wrap;margin:.6rem 0' }, f.message),
      f.removed_reason ? el('div', { class: 'alert warning small' }, 'Admin note: ', f.removed_reason) : null,
      f.appreciation_note ? el('p', { class: 'small muted', style: 'margin-bottom:.6rem' }, icon('check'), ' ', f.appreciation_note) : null,
      el('div', { class: 'row' },
        f.status === 'PUBLISHED' ? el('button', {
          class: 'btn btn-sm',
          type: 'button',
          onclick: () => {
            const eb = buildForm([
              { name: 'rating', label: 'Rating', type: 'select', required: true, options: ratingOpts },
              { name: 'message', label: 'Your experience', type: 'textarea', required: true, minLength: 10 },
            ], { rating: f.rating, message: f.message });
            const sb = submitButton('Save changes'); eb.form.append(sb);
            const m = openModal({ title: 'Edit feedback', body: eb.form });
            onSubmit(eb, sb, async (v) => { await api.patch(`/feedback/${f.id}/`, v); toast('Feedback updated.', 'success'); m.close(); drawHistory(); });
          },
        }, icon('edit'), 'Edit') : null,
        el('button', {
          class: 'btn btn-sm btn-danger',
          type: 'button',
          onclick: async () => {
            if (await confirmDialog('Delete this feedback?', { danger: true, confirmLabel: 'Delete' })) {
              await api.del(`/feedback/${f.id}/`); toast('Feedback deleted.', 'success'); drawHistory();
            }
          },
        }, icon('trash'), 'Delete')))))
    : emptyState('No feedback submitted yet', 'Share your experience using the form above.', null, 'star'));

  onSubmit(built, submitBtn, async (v) => {
    err.hidden = true;
    try {
      const created = await api.post('/feedback/', v);
      built.form.reset();
      built.inputs.rating.input.value = '5';
      appreciationHost.replaceChildren(el('div', { class: 'card appreciation-box slide-up' },
        el('div', { class: 'row', style: 'align-items:flex-start' },
          icon('award'),
          el('div', { class: 'stack' },
            el('h3', { style: 'margin:0' }, 'Thank you for your feedback!'),
            el('p', { style: 'margin:0' }, created.appreciation_note || `We appreciate your ${me.role.toLowerCase()} feedback.`),
            shareSystemBar({ label: 'Invite others to RuralLearn:' })))));
      toast('Thank you! Your feedback has been received and appreciated.', 'success');
      drawHistory();
    } catch (e) { err.hidden = false; throw e; }
  }, err);

  drawHistory();
  return page('System Feedback',
    appreciationHost,
    el('div', { class: 'grid cols-2' },
      el('div', { class: 'card' }, el('h2', {}, 'Share your experience'), el('p', { class: 'muted small' }, `Signed in as ${me.full_name} (${titleCase(me.role)}). Tell us how RuralLearn helps you and what we can improve.`), built.form),
      el('div', { class: 'card' }, el('h2', {}, 'Share RuralLearn'), el('p', { class: 'muted small' }, 'Help other students, parents, and teachers discover our school learning platform.'), shareSystemBar({ label: 'Share RuralLearn with your school & community:' }))),
    el('h2', { style: 'margin-top:.5rem' }, 'Your submitted feedback'),
    historyHost);
}

export function settingsPage() {
  const me = currentUser(); const prefs = me.preferences || {};
  const profile = buildForm([{ name: 'first_name', label: 'First name', required: true }, { name: 'last_name', label: 'Last name', required: true }, { name: 'phone', label: 'Phone' }, { name: 'bio', label: 'About me', type: 'textarea' }], me);
  const pb = submitButton('Save profile'); profile.form.append(pb);
  onSubmit(profile, pb, async (v) => { await api.patch('/auth/me/', v); toast('Profile updated.', 'success'); });
  const themeSel = el('select', { 'aria-label': 'Theme', onchange: (e) => setTheme(e.target.value) }, ['system', 'light', 'dark'].map((t) => el('option', { value: t }, titleCase(t)))); themeSel.value = getTheme();
  const notif = buildForm([['email_notifications', 'Email notifications'], ['browser_notifications', 'Browser notifications'], ['assignment_alerts', 'Assignment alerts'], ['quiz_alerts', 'Quiz alerts'], ['announcements', 'Announcements'], ['messages', 'Messages']]
    .map(([name, label]) => ({ name, label, type: 'checkbox' })), Object.fromEntries(['email_notifications', 'browser_notifications', 'assignment_alerts', 'quiz_alerts', 'announcements', 'messages'].map((k) => [k, prefs[k] !== false && (k !== 'email_notifications' && k !== 'browser_notifications' || prefs[k] === true)])));
  const nb = submitButton('Save preferences'); notif.form.append(nb);
  onSubmit(notif, nb, async (v) => {
    await api.patch('/auth/me/', { preferences: v });
    if (v.browser_notifications && 'Notification' in window && Notification.permission === 'default') await Notification.requestPermission();
    if (v.browser_notifications && !('Notification' in window)) toast('This browser does not support notifications.', 'warning');
    toast('Preferences saved.', 'success');
  });
  const pw = buildForm([{ name: 'current_password', label: 'Current password', type: 'password', required: true, autocomplete: 'current-password' }, { name: 'new_password', label: 'New password', type: 'password', required: true, minLength: 8, autocomplete: 'new-password' }, { name: 'new_password_confirm', label: 'Confirm new password', type: 'password', required: true, autocomplete: 'new-password' }]);
  const pwb = submitButton('Change password'); pw.form.append(pwb);
  onSubmit(pw, pwb, async (v) => { await api.post('/auth/change-password/', v); toast('Password changed. Please log in again.', 'success'); setTimeout(logout, 1200); });
  const sessions = el('div'); const loadSessions = () => load(sessions, () => api.get('/auth/sessions/'), (rows) => el('ul', { class: 'list' }, rows.map((s) => el('li', {}, el('span', {}, `Signed in ${fmtDate(s.created_at, true)}`),
    el('button', { class: 'btn btn-sm', type: 'button', onclick: async () => { await api.del(`/auth/sessions/${s.id}/`); toast('Session ended.', 'success'); loadSessions(); } }, 'Sign out')))));
  loadSessions(); void tokens;
  return page('Settings', el('div', { class: 'grid cols-2' }, el('div', { class: 'card' }, el('h2', {}, 'Profile'), profile.form), el('div', { class: 'card' }, el('h2', {}, 'Appearance'), el('label', {}, 'Theme ', themeSel), el('p', { class: 'muted small' }, '"System" follows your device setting.'),
    el('h2', {}, 'Notifications'), notif.form), el('div', { class: 'card' }, el('h2', {}, 'Change password'), pw.form), el('div', { class: 'card' }, el('h2', {}, 'Active sessions'), sessions)));
}
