import { api } from '../core/api.js';
import { currentUser } from '../core/auth.js';
import { el, link } from '../core/utils.js';
import { page } from '../core/router.js';
import { emptyState, load } from '../components/loading.js';

export function searchPage() {
  const q = new URLSearchParams(location.search).get('q') || ''; const role = currentUser().role.toLowerCase(); const host = el('div');
  const none = () => emptyState(q.length < 2 ? 'Type at least two letters to search' : `No results for "${q}"`, 'Try a different word or check the spelling.', null, 'search');
  const group = (title, rows, render) => (rows.length ? el('section', { class: 'card' }, el('h2', {}, title), el('ul', { class: 'list' }, rows.map((r) => el('li', {}, render(r))))) : null);
  load(host, () => api.get('/search/', { q }), (d) => {
    const parts = [group('Courses', d.courses, (c) => link(role === 'student' ? `/student/courses/${c.id}/` : `/${role}/courses/`, c.title)),
      group('Lessons', d.lessons, (l) => (role === 'student' ? link(`/student/lessons/${l.id}/`, l.title) : l.title)),
      group('Library', d.library, (r) => el('a', { href: r.url, target: '_blank', rel: 'noopener' }, `${r.title} (${r.category})`)), group('Teachers', d.teachers, (t) => t.name)].filter(Boolean);
    return parts.length ? el('div', { class: 'stack' }, parts) : none();
  });
  return page(q ? `Search: ${q}` : 'Search', host);
}
