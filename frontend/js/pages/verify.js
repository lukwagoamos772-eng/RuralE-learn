import { api } from '../core/api.js';
import { el } from '../core/utils.js';
const id = location.pathname.split('/').filter(Boolean).pop(); const host = document.getElementById('result');
api.get(`/certificates/verify/${encodeURIComponent(id)}/`, undefined).catch((e) => ({ error: e })).then((d) => {
  if (d.error) host.replaceChildren(el('div', { class: 'alert error', role: 'alert' }, el('b', {}, 'Not verified. '), 'No certificate with this ID exists.'));
  else host.replaceChildren(el('div', { class: 'alert success' }, el('b', {}, '✔ Valid certificate')), el('dl', { class: 'kv' }, el('dt', {}, 'Certificate ID'), el('dd', {}, d.certificate_id), el('dt', {}, 'Student'), el('dd', {}, d.student_name), el('dt', {}, 'Course'), el('dd', {}, d.course), el('dt', {}, 'Completed'), el('dd', {}, d.completion_date), el('dt', {}, 'Institution'), el('dd', {}, d.institution)));
});
