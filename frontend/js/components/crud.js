import { api } from '../core/api.js';
import { el, debounce } from '../core/utils.js';
import { icon } from '../core/icons.js';
import { buildForm, onSubmit, submitButton } from './form.js';
import { openModal, confirmDialog } from './modal.js';
import { dataTable } from './data-table.js';
import { paginator } from './pagination.js';
import { emptyState, skeleton, errorState } from './loading.js';
import { toast, toastError } from './toast.js';

/** Generic searchable, paginated list with create/edit/delete in a modal. */
export function crudPage({ title, endpoint, columns, fields, filters = [], canCreate = true, canEdit = true, canDelete = true, rowActions, searchable = true,
  createLabel = 'Add', prepare, toolbarExtra, emptyText = 'Nothing here yet.', pageSize = 20, params = {}, editFields, wide = false, header = true, defaults = {} }) {
  const state = { page: 1, search: '', filters: {} };
  const list = el('div', { 'aria-live': 'polite' });
  const root = el('section', { class: 'stack' });

  async function reload() {
    list.replaceChildren(skeleton());
    try {
      const data = await api.get(endpoint, { page: state.page, page_size: pageSize, search: state.search, ...params, ...state.filters });
      const rows = Array.isArray(data) ? data : data.results; const count = Array.isArray(data) ? data.length : data.count;
      if (!rows.length) { list.replaceChildren(emptyState(emptyText, state.search ? 'Try a different search.' : '', canCreate ? el('button', { class: 'btn btn-primary', type: 'button', onclick: () => openForm() }, createLabel) : null)); return; }
      const actions = (row) => [...(rowActions ? rowActions(row, reload) : []),
        canEdit ? el('button', { class: 'btn btn-sm', type: 'button', onclick: () => openForm(row), 'aria-label': `Edit ${row.name || row.title || row.id}` }, icon('edit'), 'Edit') : null,
        canDelete ? el('button', { class: 'btn btn-sm btn-danger', type: 'button', onclick: () => remove(row), 'aria-label': `Delete ${row.name || row.title || row.id}` }, icon('trash')) : null];
      list.replaceChildren(dataTable({ columns, rows, actions: canEdit || canDelete || rowActions ? actions : null }), paginator({ count, page: state.page, pageSize, onPage: (p) => { state.page = p; reload(); } }));
    } catch (e) { list.replaceChildren(errorState(e, reload)); }
  }
  async function remove(row) {
    if (!(await confirmDialog(`Delete "${row.name || row.title || 'this item'}"? This cannot be undone.`, { confirmLabel: 'Delete', danger: true }))) return;
    try { await api.del(`${endpoint}${row.id}/`); toast('Deleted.', 'success'); reload(); } catch (e) { toastError(e); }
  }
  function openForm(row) {
    const built = buildForm(row && editFields ? editFields : fields, row || defaults);
    const errBox = el('div', { class: 'alert error', hidden: true });
    const save = submitButton(row ? 'Save changes' : createLabel);
    built.form.append(el('div', { class: 'form-actions' }, save), errBox);
    const m = openModal({ title: row ? `Edit ${title.toLowerCase()}` : createLabel, body: built.form, wide });
    onSubmit(built, save, async (payload) => {
      if (prepare && !(payload instanceof FormData)) payload = prepare(payload, row);
      try {
        if (row) await api.patch(`${endpoint}${row.id}/`, payload); else await api.post(endpoint, payload);
      } catch (err) { errBox.hidden = false; throw err; }
      toast(row ? 'Changes saved.' : 'Created successfully.', 'success'); m.close(); reload();
    }, errBox);
  }
  const search = el('input', { type: 'search', placeholder: 'Search…', 'aria-label': 'Search', oninput: debounce((e) => { state.search = e.target.value; state.page = 1; reload(); }) });
  const toolbar = el('div', { class: 'toolbar' }, searchable ? search : null,
    ...filters.map((f) => { const s = el('select', { 'aria-label': f.label, onchange: (e) => { state.filters[f.name] = e.target.value; state.page = 1; reload(); } }, el('option', { value: '' }, f.label), ...f.options.map((o) => el('option', { value: o.value }, o.label))); return s; }),
    toolbarExtra ? toolbarExtra(reload) : null);
  if (header) root.append(el('div', { class: 'page-head' }, el('h1', {}, title), canCreate ? el('button', { class: 'btn btn-primary', type: 'button', onclick: () => openForm() }, icon('plus'), createLabel) : null));
  root.append(toolbar, list);
  reload();
  return root;
}
