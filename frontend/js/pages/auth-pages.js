import { api } from '../core/api.js';
import { login, register, loadUser, homeFor, ROLE_PREFIX } from '../core/auth.js';
import { el } from '../core/utils.js';
import { icon } from '../core/icons.js';
import { buildForm, onSubmit, submitButton } from '../components/form.js';
import { themeSelect } from '../core/theme.js';
import { toast } from '../components/toast.js';
import { registerServiceWorker } from '../pwa/install.js';

registerServiceWorker();
const params = new URLSearchParams(location.search);
const host = document.getElementById('auth-form');
const note = document.getElementById('auth-note');
const stage = document.getElementById('auth-stage');
const titleEl = document.getElementById('auth-title');
const subEl = document.getElementById('auth-subtitle');
const switchRow = document.getElementById('auth-switch-row');
const err = el('div', { class: 'alert error', hidden: true, role: 'alert' });
document.getElementById('theme-slot')?.append(themeSelect());

let mode = document.body.dataset.page;
const pw = (name = 'password', label = 'Password', ac = 'current-password') => ({
  name, label, type: 'password', required: true, minLength: mode === 'login' ? 1 : 8, autocomplete: ac,
});
const redirectAfter = (data) => {
  const next = params.get('next');
  const mine = `/${ROLE_PREFIX[data.user.role]}/`;
  location.href = next && next.startsWith(mine) ? next : data.redirect;
};

function rememberKey(val) {
  try {
    if (val === undefined) return localStorage.getItem('rl_remember_id') || '';
    if (val) localStorage.setItem('rl_remember_id', val);
    else localStorage.removeItem('rl_remember_id');
  } catch { /* ignore private mode */ }
  return '';
}

function eyeSvg(visible) {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  svg.setAttribute('viewBox', '0 0 24 24');
  svg.setAttribute('class', 'icon');
  svg.setAttribute('aria-hidden', 'true');
  const d = visible
    ? 'M17.9 17.9A10.9 10.9 0 0112 20c-7 0-11-8-11-8a18.5 18.5 0 015.1-5.9M9.9 4.2A10.4 10.4 0 0112 4c7 0 11 8 11 8a18.5 18.5 0 01-2.2 3.2M1 1l22 22M10.6 10.6a2 2 0 102.8 2.8'
    : 'M1 12s4-8 11-8 11 8 11 8-4 8-11 8-11-8-11-8zM12 15a3 3 0 100-6 3 3 0 000 6z';
  const path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
  path.setAttribute('d', d);
  svg.append(path);
  return svg;
}

const FIELD_ICONS = {
  identifier: 'user',
  first_name: 'user',
  last_name: 'user',
  email: 'mail',
  role: 'school',
  password: 'lock',
  password_confirm: 'lock',
};

function enhanceAuthForm(built, submitLabel, extraBeforeSubmit) {
  for (const [name, { input }] of Object.entries(built.inputs)) {
    const field = input.closest('.field');
    const lbl = field?.querySelector('label');
    if (!field || !lbl) continue;
    field.classList.add('auth-field');
    lbl.classList.add('sr-only');
    if (input.tagName === 'INPUT') input.placeholder = lbl.textContent.replace(/\*$/, '').trim();
    const wrap = el('div', { class: 'auth-input-wrap' });
    input.replaceWith(wrap);
    wrap.append(el('span', { class: 'auth-input-icon', 'aria-hidden': 'true' }, icon(FIELD_ICONS[name] || 'user')), input);
    if (input.type === 'password') {
      wrap.classList.add('has-toggle');
      const toggle = el('button', {
        type: 'button',
        class: 'auth-eye-btn',
        'aria-label': `Show ${input.placeholder.toLowerCase()}`,
        'aria-pressed': 'false',
        onclick: () => {
          const show = input.type === 'password';
          input.type = show ? 'text' : 'password';
          toggle.setAttribute('aria-pressed', String(show));
          toggle.setAttribute('aria-label', `${show ? 'Hide' : 'Show'} ${input.placeholder.toLowerCase()}`);
          toggle.replaceChildren(eyeSvg(show));
        },
      }, eyeSvg(false));
      wrap.append(toggle);
    }
  }
  if (built.inputs.first_name && built.inputs.last_name) {
    const fn = built.inputs.first_name.input.closest('.field');
    const ln = built.inputs.last_name.input.closest('.field');
    const row = el('div', { class: 'auth-name-row' });
    fn.before(row);
    row.append(fn, ln);
  }
  const btn = el('button', { type: 'submit', class: 'btn btn-auth-primary' }, submitLabel);
  if (extraBeforeSubmit) built.form.append(extraBeforeSubmit);
  built.form.append(el('div', { class: 'form-actions' }, btn), err);
  return btn;
}

function welcomeAndRedirect(data, kind) {
  const firstName = data.user.first_name || data.user.username;
  const msg = kind === 'register'
    ? `Welcome to RuralLearn, ${firstName}! Preparing your dashboard…`
    : `Welcome back, ${firstName}! Taking you to your dashboard…`;
  try { sessionStorage.setItem('rl_welcome_user', JSON.stringify({ name: firstName, role: data.user.role, kind })); } catch { /* ignore */ }
  note.replaceChildren(el('div', { class: 'alert success auth-welcome-banner', role: 'status' }, icon('check'), el('span', {}, msg)));
  toast(kind === 'register' ? `Welcome to RuralLearn, ${firstName}!` : `Welcome back, ${firstName}!`, 'success');
  setTimeout(() => redirectAfter(data), 550);
}

function mount(fields, values, label, handler) {
  const built = buildForm(fields, values);
  const btn = submitButton(label);
  built.form.append(el('div', { class: 'form-actions' }, btn), err);
  host.replaceChildren(built.form);
  onSubmit(built, btn, async (v) => { err.hidden = true; try { await handler(v); } catch (e) { err.hidden = false; throw e; } }, err);
}

function renderSplitAuth(targetMode) {
  mode = targetMode;
  document.body.dataset.page = mode;
  document.title = `${mode === 'login' ? 'Sign In' : 'Sign Up'} · RuralLearn`;
  err.hidden = true;
  err.textContent = '';
  note.replaceChildren();
  if (titleEl) titleEl.textContent = mode === 'login' ? 'Sign In' : 'Sign Up';
  if (subEl) subEl.textContent = 'Your dream site for academic excellence';
  if (switchRow) {
    switchRow.replaceChildren(
      mode === 'login' ? 'Do you have an account? ' : 'Already have an account? ',
      el('a', { href: mode === 'login' ? '/register/' : '/login/', 'data-auth-switch': mode === 'login' ? 'register' : 'login' }, mode === 'login' ? 'Sign Up' : 'Sign In'),
    );
  }

  if (mode === 'login') {
    if (params.get('expired')) note.replaceChildren(el('div', { class: 'alert warning' }, 'Your session has expired. Please sign in again.'));
    const savedId = rememberKey();
    const rememberBox = el('input', { type: 'checkbox', checked: !!savedId });
    const metaRow = el('div', { class: 'auth-meta-row' },
      el('label', { class: 'auth-remember' }, rememberBox, el('span', {}, 'Remember me')),
      el('a', { href: '/forgot-password/', class: 'auth-forgot-link' }, 'Forgot Password?'));
    const built = buildForm([{ name: 'identifier', label: 'Email or username', required: true, autocomplete: 'username' }, pw()], { identifier: savedId });
    const btn = enhanceAuthForm(built, 'Sign In', metaRow);
    host.replaceChildren(built.form);
    onSubmit(built, btn, async (v) => {
      err.hidden = true;
      try {
        const data = await login(v.identifier, v.password);
        rememberKey(rememberBox.checked ? v.identifier.trim() : '');
        welcomeAndRedirect(data, 'login');
      } catch (e) { err.hidden = false; throw e; }
    }, err);
  } else {
    note.replaceChildren(el('p', { class: 'muted small', style: 'margin-bottom:.75rem' }, 'Join as a student or parent. Teachers and administrators are added by your school.'));
    const built = buildForm([
      { name: 'first_name', label: 'First name', required: true, autocomplete: 'given-name' },
      { name: 'last_name', label: 'Last name', required: true, autocomplete: 'family-name' },
      { name: 'email', label: 'Email', type: 'email', required: true, autocomplete: 'email' },
      { name: 'role', label: 'I am a', type: 'select', required: true, numeric: false, options: [{ value: 'STUDENT', label: 'Student' }, { value: 'PARENT', label: 'Parent' }] },
      pw('password', 'Password', 'new-password'),
      { name: 'password_confirm', label: 'Confirm password', type: 'password', required: true, autocomplete: 'new-password' },
    ], { role: 'STUDENT' });
    const btn = enhanceAuthForm(built, 'Sign Up');
    host.replaceChildren(built.form);
    onSubmit(built, btn, async (v) => {
      err.hidden = true;
      try {
        if (v.password !== v.password_confirm) {
          const e = new Error('Passwords do not match.');
          e.errors = { password_confirm: ['Passwords do not match.'] };
          throw e;
        }
        delete v.password_confirm;
        const data = await register(v);
        welcomeAndRedirect(data, 'register');
      } catch (e) { err.hidden = false; throw e; }
    }, err);
  }
}

function switchAuthMode(targetMode, { push = true } = {}) {
  if (!stage || targetMode === mode) return;
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const nextUrl = `${targetMode === 'login' ? '/login/' : '/register/'}${location.search}`;
  if (push) history.pushState({ mode: targetMode }, '', nextUrl);
  if (reduce) { renderSplitAuth(targetMode); return; }
  stage.classList.remove('is-entering');
  stage.classList.add('is-leaving');
  setTimeout(() => {
    renderSplitAuth(targetMode);
    stage.classList.remove('is-leaving');
    void stage.offsetWidth;
    stage.classList.add('is-entering');
    host.querySelector('input,select')?.focus();
  }, 210);
}

(async () => {
  if (['login', 'register'].includes(mode)) {
    const u = await loadUser();
    if (u) { location.replace(homeFor(u)); return; }
    renderSplitAuth(mode);
    document.addEventListener('click', (e) => {
      const a = e.target.closest('a[data-auth-switch]');
      if (!a || e.defaultPrevented || e.metaKey || e.ctrlKey || e.shiftKey) return;
      e.preventDefault();
      switchAuthMode(a.dataset.authSwitch, { push: true });
    });
    window.addEventListener('popstate', () => {
      const target = location.pathname.startsWith('/register') ? 'register' : 'login';
      switchAuthMode(target, { push: false });
    });
  } else if (mode === 'forgot') {
    mount([{ name: 'email', label: 'Email address', type: 'email', required: true }], {}, 'Send reset link', async (v) => {
      await api.post('/auth/forgot-password/', v, { auth: false });
      host.replaceChildren(el('div', { class: 'alert success' }, 'If that email is registered, a reset link has been sent. In local demo mode the link is printed in the server console.'));
    });
  } else if (mode === 'reset') {
    mount([pw('new_password', 'New password', 'new-password'), { name: 'new_password_confirm', label: 'Confirm new password', type: 'password', required: true, autocomplete: 'new-password' }], {}, 'Reset password',
      async (v) => {
        await api.post('/auth/reset-password/', { ...v, uid: params.get('uid'), token: params.get('token') }, { auth: false });
        toast('Password reset. You can log in now.', 'success');
        setTimeout(() => { location.href = '/login/'; }, 1200);
      });
  } else if (mode === 'verify') {
    try {
      await api.post('/auth/verify-email/', { token: params.get('token') }, { auth: false });
      host.replaceChildren(el('div', { class: 'alert success' }, 'Your email address is verified.'), el('p', {}, el('a', { class: 'btn btn-primary', href: '/login/' }, 'Continue to login')));
    } catch (e) { host.replaceChildren(el('div', { class: 'alert error' }, e.message)); }
  }
})();
