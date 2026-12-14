import { api } from '../core/api.js';
import { logout, ROLE_PREFIX } from '../core/auth.js';
import { NAV, BOTTOM } from '../core/nav.js';
import { el, link } from '../core/utils.js';
import { icon } from '../core/icons.js';
import { themeSelect } from '../core/theme.js';
import { mountView, navigate } from '../core/router.js';
import { startNotificationPolling, syncBadge } from '../pwa/offline.js';
import { toast } from './toast.js';

export const brand = () => el('a', { class: 'brand', href: '/' }, el('span', { class: 'logo', 'aria-hidden': 'true' }, 'R'), 'RuralLearn');

export function shareSystemBar({ label = 'Share RuralLearn:', compact = false } = {}) {
  const shareUrl = `${location.origin}/`;
  const shareText = 'Learn without limits on RuralLearn — our school e-learning platform:';
  const copyBtn = el('button', {
    class: `btn btn-sm share-btn share-btn-copy`,
    type: 'button',
    onclick: async () => {
      let ok = false;
      try {
        if (navigator.clipboard && window.isSecureContext) { await navigator.clipboard.writeText(shareUrl); ok = true; }
      } catch { /* fallback below */ }
      if (!ok) {
        const ta = el('textarea', { readonly: true, style: 'position:fixed;left:-9999px' });
        ta.value = shareUrl; document.body.append(ta); ta.select();
        try { ok = document.execCommand('copy'); } catch { ok = false; }
        ta.remove();
      }
      if (ok) {
        toast('System link copied to clipboard.', 'success');
        const prev = copyBtn.textContent; copyBtn.textContent = 'Copied!';
        setTimeout(() => { copyBtn.textContent = prev; }, 2000);
      } else toast(`Copy this link: ${shareUrl}`, 'info', 7000);
    },
  }, icon('link'), 'Copy link');

  const platforms = [
    ['WhatsApp', 'share-btn-wa', `https://wa.me/?text=${encodeURIComponent(`${shareText} ${shareUrl}`)}`],
    ['Facebook', 'share-btn-fb', `https://www.facebook.com/sharer/sharer.php?u=${encodeURIComponent(shareUrl)}`],
    ['X', 'share-btn-x', `https://twitter.com/intent/tweet?text=${encodeURIComponent(shareText)}&url=${encodeURIComponent(shareUrl)}`],
    ['Telegram', 'share-btn-tg', `https://t.me/share/url?url=${encodeURIComponent(shareUrl)}&text=${encodeURIComponent(shareText)}`],
    ['LinkedIn', 'share-btn-in', `https://www.linkedin.com/sharing/share-offsite/?url=${encodeURIComponent(shareUrl)}`],
    ['Email', 'share-btn-mail', `mailto:?subject=${encodeURIComponent('RuralLearn e-Learning System')}&body=${encodeURIComponent(`${shareText}\n\n${shareUrl}`)}`],
  ];
  const nativeBtn = typeof navigator.share === 'function'
    ? el('button', {
      class: 'btn btn-sm share-btn',
      type: 'button',
      onclick: () => navigator.share({ title: 'RuralLearn', text: shareText, url: shareUrl }).catch(() => {}),
    }, icon('share'), 'Share')
    : null;

  return el('div', { class: `share-bar${compact ? ' compact' : ''}`, role: 'group', 'aria-label': 'Share system link' },
    label ? el('span', { class: 'small muted share-label' }, label) : null,
    ...platforms.map(([name, cls, href]) => el('a', {
      class: `btn btn-sm share-btn ${cls}`,
      href,
      target: href.startsWith('mailto:') ? null : '_blank',
      rel: href.startsWith('mailto:') ? null : 'noopener noreferrer',
      'aria-label': `Share RuralLearn on ${name}`,
    }, name)),
    copyBtn,
    nativeBtn);
}

export function publicHeader(user) {
  const nav = el('nav', { class: 'site-nav', id: 'site-nav', 'aria-label': 'Main' },
    ...[['/', 'Home'], ['/courses/', 'Courses'], ['/library/', 'Library'], ['/about/', 'About'], ['/faq/', 'FAQ'], ['/contact/', 'Contact']]
      .map(([h, t]) => el('a', { href: h, 'aria-current': location.pathname === h ? 'page' : null }, t)),
    user ? el('a', { class: 'btn btn-primary', href: `/${ROLE_PREFIX[user.role]}/dashboard/` }, 'Dashboard')
      : [el('a', { class: 'btn', href: '/login/' }, 'Login'), el('a', { class: 'btn btn-primary', href: '/register/' }, 'Register')], themeSelect());
  const toggle = el('button', { class: 'btn btn-ghost btn-icon menu-toggle', type: 'button', 'aria-label': 'Open menu', 'aria-controls': 'site-nav', 'aria-expanded': 'false' }, icon('menu'));
  toggle.addEventListener('click', () => { const open = document.body.classList.toggle('drawer-open'); toggle.setAttribute('aria-expanded', String(open)); });
  const backdrop = el('div', { class: 'backdrop', onclick: () => document.body.classList.remove('drawer-open') });
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape') document.body.classList.remove('drawer-open'); });
  return el('header', { class: 'site-header' }, el('div', { class: 'container' }, brand(), toggle, nav), backdrop);
}

export function publicFooter() {
  const col = (title, links) => el('div', {}, el('h3', {}, title), el('ul', {}, links.map(([h, t]) => el('li', {}, el('a', { href: h }, t)))));
  return el('footer', { class: 'site-footer' }, el('div', { class: 'container' }, el('div', { class: 'cols' },
    el('div', {}, brand(), el('p', { class: 'muted small' }, 'Learning without limits, even where connectivity is limited.')),
    col('Learn', [['/courses/', 'Courses'], ['/library/', 'Library'], ['/register/', 'Register']]),
    col('Company', [['/about/', 'About'], ['/contact/', 'Contact'], ['/faq/', 'FAQ']]),
    col('Legal', [['/privacy/', 'Privacy'], ['/terms/', 'Terms'], ['/contact/', 'Support']])),
    el('div', { class: 'row between', style: 'margin-top:1rem' },
      el('p', { class: 'muted small', style: 'margin:0' }, `© ${new Date().getFullYear()} RuralLearn. All rights reserved.`),
      shareSystemBar({ label: 'Share:', compact: true }))));
}

/** Layout for anonymous visitors on /courses/ and /library/. */
export function mountPublic(user) {
  const main = el('main', { id: 'main', class: 'container', style: 'padding-block:1.5rem' });
  document.body.replaceChildren(el('a', { class: 'skip-link', href: '#main' }, 'Skip to content'), publicHeader(user), main, publicFooter());
  mountView(main);
}

export function mountApp(user) {
  const role = ROLE_PREFIX[user.role].toLowerCase();
  const items = NAV[role];
  const sidebar = el('nav', { class: 'sidebar', id: 'sidebar', 'aria-label': 'Primary' }, items.map((i) => el('a', { href: `/${role}/${i.path}/`, 'data-link': '', 'data-path': i.path }, icon(i.icon), i.label)));
  const bottom = el('nav', { class: 'bottom-nav', 'aria-label': 'Quick navigation' }, BOTTOM[role].map((p) => { const i = items.find((x) => x.path === p); return el('a', { href: `/${role}/${p}/`, 'data-link': '', 'data-path': p }, icon(i.icon), el('span', {}, i.label.split(' ')[0])); }));
  const toggle = el('button', { class: 'btn btn-ghost btn-icon menu-toggle', type: 'button', 'aria-label': 'Open navigation', 'aria-controls': 'sidebar', 'aria-expanded': 'false' }, icon('menu'));
  const close = () => { document.body.classList.remove('drawer-open'); toggle.setAttribute('aria-expanded', 'false'); };
  toggle.addEventListener('click', () => { const open = document.body.classList.toggle('drawer-open'); toggle.setAttribute('aria-expanded', String(open)); });
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape') close(); });
  const count = el('span', { class: 'count', hidden: true }, '0');
  const bell = el('a', { class: 'btn btn-ghost btn-icon bell', href: `/${role}/notifications/`, 'data-link': '', 'aria-label': 'Notifications' }, icon('bell'), count);
  const menu = el('div', { class: 'menu', hidden: true, role: 'menu' }, el('a', { href: `/${role}/settings/`, 'data-link': '', role: 'menuitem' }, icon('settings'), 'Settings'),
    el('button', { type: 'button', role: 'menuitem', onclick: logout }, icon('logout'), 'Log out'));
  const userBtn = el('button', { class: 'btn btn-ghost', type: 'button', 'aria-haspopup': 'true', 'aria-expanded': 'false' }, icon('user'), el('span', { class: 'small' }, user.first_name || user.username));
  userBtn.addEventListener('click', (e) => { e.stopPropagation(); menu.hidden = !menu.hidden; userBtn.setAttribute('aria-expanded', String(!menu.hidden)); });
  document.addEventListener('click', () => { menu.hidden = true; userBtn.setAttribute('aria-expanded', 'false'); });
  const searchInput = el('input', { type: 'search', name: 'q', placeholder: 'Search…', 'aria-label': 'Global search', style: 'min-height:40px;padding:.3rem .7rem;border:1px solid var(--color-border);border-radius:8px;background:var(--color-surface);width:min(34vw,240px)' });
  const searchForm = el('form', { role: 'search', onsubmit: (e) => { e.preventDefault(); if (searchInput.value.trim()) navigate(`/${role}/search/?q=${encodeURIComponent(searchInput.value.trim())}`); } }, searchInput);
  const header = el('header', { class: 'app-header' }, toggle, brand(), el('span', { class: 'grow' }), searchForm, syncBadge(), themeSelect(), bell, el('div', { class: 'user-menu' }, userBtn, menu));
  const main = el('main', { class: 'app-main', id: 'main' });
  const app = el('div', { class: 'app' }, header, sidebar, main);
  document.body.replaceChildren(el('a', { class: 'skip-link', href: '#main' }, 'Skip to content'), app, bottom, el('div', { class: 'backdrop', onclick: close }));
  mountView(main);
  const mark = () => document.querySelectorAll('[data-path]').forEach((a) => { const on = location.pathname.startsWith(a.getAttribute('href')); if (on) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current'); });
  let lastY = Math.max(0, window.scrollY); let scrollTick = false; let idleTimer = null;
  const setBottomHidden = (hidden) => {
    bottom.classList.toggle('is-hidden', hidden);
    bottom.setAttribute('aria-hidden', String(hidden));
  };
  const scheduleShow = (delay = 320) => {
    clearTimeout(idleTimer);
    idleTimer = setTimeout(() => setBottomHidden(false), delay);
  };
  window.addEventListener('scroll', () => {
    if (scrollTick) return;
    scrollTick = true;
    requestAnimationFrame(() => {
      const y = Math.max(0, window.scrollY);
      if (Math.abs(y - lastY) >= 4) {
        setBottomHidden(true); // hide smoothly while scrolling either down or up
        lastY = y;
      }
      scheduleShow(320);
      scrollTick = false;
    });
  }, { passive: true });
  if ('onscrollend' in window) window.addEventListener('scrollend', () => scheduleShow(120), { passive: true });
  window.addEventListener('rl:route', () => { mark(); close(); clearTimeout(idleTimer); lastY = 0; setBottomHidden(false); });
  let previous = null;
  startNotificationPolling((n) => {
    count.textContent = n > 99 ? '99+' : String(n); count.hidden = n === 0;
    if (previous !== null && n > previous && user.preferences && user.preferences.browser_notifications === true && 'Notification' in window && Notification.permission === 'granted') {
      new Notification('RuralLearn', { body: 'You have new notifications.', icon: '/ui/assets/icons/icon-192.png' });
    }
    previous = n;
  });
}
