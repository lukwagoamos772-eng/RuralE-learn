/** Scripts for public pages: header/footer, stats count-up, testimonials, reveal animations, catalogue. */
import { api, request } from '../core/api.js';
import { loadUser, ROLE_PREFIX } from '../core/auth.js';
import { el, link, badge, fmtDate } from '../core/utils.js';
import { publicHeader, publicFooter } from '../components/shell.js';
import { emptyState, load } from '../components/loading.js';
import { page } from '../core/router.js';
import { registerServiceWorker } from '../pwa/install.js';

export function publicCoursesPage() {
  const host = el('div'); const search = el('input', { type: 'search', placeholder: 'Search courses…', 'aria-label': 'Search courses', style: 'min-height:44px;padding:.4rem .7rem;width:100%;max-width:420px' });
  const draw = () => load(host, () => api.list('/courses/', { search: search.value }), (rows) => rows.length ? el('div', { class: 'grid cols-auto' }, rows.map((c) => el('article', { class: 'card hoverable' }, el('h3', {}, c.title), el('p', { class: 'muted small' }, c.description.slice(0, 140)),
    el('div', { class: 'row' }, c.subject_name ? badge(c.subject_name) : null, badge(`${c.lesson_count} lessons`)), el('p', {}, link('/login/?next=/student/courses/', 'Log in to enrol', { class: 'btn btn-sm btn-primary' }))))) : emptyState('No courses available yet.', 'Please check back soon.', null, 'book'));
  search.addEventListener('input', () => { clearTimeout(search._t); search._t = setTimeout(draw, 300); }); draw();
  return page('Courses', el('div', { class: 'toolbar' }, search), host);
}

async function init() {
  registerServiceWorker();
  if (document.body.dataset.page === 'home') {
    // Solid top nav after scrolling past the hero top, plus a gentle parallax on the hero photo.
    const still = matchMedia('(prefers-reduced-motion: reduce)').matches; let ticking = false;
    const onScroll = () => {
      if (ticking) return; ticking = true;
      requestAnimationFrame(() => {
        const y = window.scrollY;
        document.body.classList.toggle('is-scrolled', y > 40);
        if (!still) document.body.style.setProperty('--hero-shift', `${Math.min(y, 900) * 0.35}px`);
        ticking = false;
      });
    };
    window.addEventListener('scroll', onScroll, { passive: true });
    onScroll();
  }
  const user = await loadUser();
  const h = document.getElementById('site-header'); const f = document.getElementById('site-footer');
  if (h) h.replaceWith(publicHeader(user)); if (f) f.replaceWith(publicFooter());
  const settings = await api.get('/system/public/', undefined).catch(() => null);
  document.querySelectorAll('[data-inst]').forEach((n) => { if (settings && settings[n.dataset.inst]) n.textContent = settings[n.dataset.inst]; });
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const io = 'IntersectionObserver' in window ? new IntersectionObserver((es) => es.forEach((e) => { if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); } }), { threshold: 0.12 }) : null;
  document.querySelectorAll('.reveal').forEach((n, i) => { n.style.setProperty('--i', i % 6); if (io && !reduce) io.observe(n); else n.classList.add('in'); });
  const statsHost = document.getElementById('stats');
  if (statsHost) {
    const s = await api.get('/analytics/public-stats/').catch(() => null);
    const items = [['students', 'Active students'], ['courses', 'Courses'], ['teachers', 'Teachers'], ['lessons', 'Lessons'], ['assessments', 'Assessments']];
    statsHost.replaceChildren(...items.map(([k, label]) => { const b = el('b', {}, '0'); const target = s ? s[k] : 0;
      if (reduce || !target) b.textContent = s ? String(target) : '—'; else { const t0 = performance.now(); const step = (t) => { const p = Math.min(1, (t - t0) / 1200); b.textContent = String(Math.round(target * p)); if (p < 1) requestAnimationFrame(step); }; requestAnimationFrame(step); }
      return el('div', { class: 'stat card reveal in' }, b, el('span', { class: 'muted' }, label)); }));
  }
  const tHost = document.getElementById('testimonials');
  const tMeta = document.getElementById('testimonials-meta');
  const tAction = document.getElementById('testimonials-action');
  if (tHost) {
    let activeRole = '';
    const stars = (n) => el('span', { class: 'rating-stars', 'aria-label': `${n} out of 5 stars` }, '★'.repeat(n) + '☆'.repeat(5 - n));
    const drawFeedback = async () => {
      const data = await request('/feedback/public/', { auth: false, params: activeRole ? { role: activeRole } : {} }).catch(() => null);
      if (tMeta) {
        const filters = [['', 'All'], ['STUDENT', 'Students'], ['PARENT', 'Parents'], ['TEACHER', 'Teachers']].map(([r, label]) =>
          el('button', {
            type: 'button',
            class: `btn btn-sm${activeRole === r ? ' btn-primary' : ''}`,
            'aria-pressed': String(activeRole === r),
            onclick: () => { activeRole = r; drawFeedback(); },
          }, label));
        const summary = data && data.count
          ? el('p', { class: 'muted small' }, `${data.average_rating} / 5 average from ${data.count} real ${data.count === 1 ? 'review' : 'reviews'}`)
          : el('p', { class: 'muted small' }, 'Real experiences shared by our students, parents, and teachers.');
        tMeta.replaceChildren(summary, el('div', { class: 'row', style: 'justify-content:center;margin-bottom:1.5rem' }, ...filters));
      }
      if (!data || !data.results.length) {
        tHost.replaceChildren(el('div', { class: 'card empty', style: 'grid-column:1/-1' },
          el('p', { style: 'margin:0' }, activeRole ? 'No feedback from this group yet.' : 'No community feedback shared yet. Students, parents, and teachers can share their experience after signing in.')));
        return;
      }
      tHost.replaceChildren(...data.results.map((t) => el('figure', { class: 'card feedback-card reveal in', style: 'margin:0' },
        el('div', { class: 'row between', style: 'margin-bottom:.6rem' }, stars(t.rating), badge(t.role)),
        el('blockquote', { style: 'margin:0 0 .85rem' }, `“${t.message}”`),
        el('figcaption', { class: 'row between muted small' }, el('strong', {}, t.name), el('span', {}, fmtDate(t.created_at))))));
    };
    drawFeedback();
    if (tAction) {
      const canSubmit = user && ['STUDENT', 'PARENT', 'TEACHER'].includes(user.role);
      tAction.replaceChildren(canSubmit
        ? el('a', { class: 'btn btn-primary', href: `/${ROLE_PREFIX[user.role]}/feedback/` }, 'Share your experience')
        : el('a', { class: 'btn', href: '/login/' }, 'Sign in to share your experience'));
    }
  }
  const contact = document.getElementById('contact-details');
  if (contact && settings) contact.replaceChildren(el('dl', { class: 'kv' }, el('dt', {}, 'Email'), el('dd', {}, el('a', { href: `mailto:${settings.contact_email}` }, settings.contact_email)), el('dt', {}, 'Phone'), el('dd', {}, settings.contact_phone || '—'), el('dt', {}, 'Address'), el('dd', {}, settings.contact_address || '—')));
}
if (document.body.dataset.public !== undefined) init();
