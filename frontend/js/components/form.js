import { api } from '../core/api.js';
import { el } from '../core/utils.js';
import { validateField } from '../core/validation.js';
/**
 * Field spec: {name,label,type,required,options:[{value,label}],optionsFrom:{endpoint,value,label,params},hint,min,max,help}
 * types: text email password number textarea select multiselect checkbox date datetime-local time file lines
 */
export function buildForm(fields, values = {}) {
  const form = el('form', { novalidate: true });
  const inputs = {}; let hasFile = false;
  const toLocal = (v) => (v ? new Date(new Date(v).getTime() - new Date(v).getTimezoneOffset() * 60000).toISOString().slice(0, 16) : '');
  for (const f of fields) {
    const id = `f-${f.name}-${Math.random().toString(36).slice(2, 7)}`;
    const errId = `${id}-err`; let input;
    const val = values[f.name];
    if (f.type === 'textarea' || f.type === 'lines') { input = el('textarea', { id, name: f.name }); input.value = f.type === 'lines' ? (val || []).join('\n') : (val ?? ''); }
    else if (f.type === 'select' || f.type === 'multiselect') {
      input = el('select', { id, name: f.name, multiple: f.type === 'multiselect' });
      const fill = (opts) => {
        input.replaceChildren(...(f.type === 'select' && !f.required ? [el('option', { value: '' }, '— none —')] : []), ...opts.map((o) => el('option', { value: o.value }, o.label)));
        if (f.type === 'multiselect') [...input.options].forEach((o) => { o.selected = (val || []).map(String).includes(o.value); });
        else input.value = val ?? '';
      };
      fill(f.options || []);
      if (f.optionsFrom) api.list(f.optionsFrom.endpoint, f.optionsFrom.params).then((rows) => fill(rows.map((r) => ({ value: r[f.optionsFrom.value || 'id'], label: r[f.optionsFrom.label || 'name'] })))).catch(() => {});
    } else if (f.type === 'checkbox') { input = el('input', { id, name: f.name, type: 'checkbox' }); input.checked = !!val; }
    else if (f.type === 'file') { input = el('input', { id, name: f.name, type: 'file', accept: f.accept }); hasFile = true; }
    else { input = el('input', { id, name: f.name, type: f.type || 'text', min: f.min, max: f.max, minlength: f.minLength, autocomplete: f.autocomplete }); input.value = f.type === 'datetime-local' ? toLocal(val) : (val ?? ''); }
    if (f.required && f.type !== 'checkbox') { input.required = true; input.setAttribute('aria-required', 'true'); }
    input.setAttribute('aria-describedby', errId);
    const err = el('div', { class: 'error', id: errId, role: 'alert' });
    inputs[f.name] = { input, err, spec: f };
    const label = f.type === 'checkbox'
      ? el('label', { for: id }, input, f.label)
      : el('label', { for: id }, f.label, f.required ? el('span', { class: 'req', 'aria-hidden': 'true' }, '*') : null);
    form.append(el('div', { class: `field${f.type === 'checkbox' ? ' check' : ''}` }, f.type === 'checkbox' ? label : [label, input], f.hint ? el('div', { class: 'hint' }, f.hint) : null, err));
    input.addEventListener('blur', () => showErr(f.name, validateField(input)));
  }
  function showErr(name, msg) { const { input, err } = inputs[name]; err.textContent = msg || ''; if (msg) input.setAttribute('aria-invalid', 'true'); else input.removeAttribute('aria-invalid'); }
  function validate() {
    let ok = true; let firstBad = null;
    for (const [name, { input }] of Object.entries(inputs)) { const m = input.type === 'checkbox' ? '' : validateField(input); showErr(name, m); if (m) { ok = false; firstBad = firstBad || input; } }
    if (firstBad) firstBad.focus();
    return ok;
  }
  function values_() {
    const out = {};
    for (const [name, { input, spec }] of Object.entries(inputs)) {
      if (spec.type === 'checkbox') out[name] = input.checked;
      else if (spec.type === 'multiselect') out[name] = [...input.selectedOptions].map((o) => Number(o.value) || o.value);
      else if (spec.type === 'file') out[name] = input.files[0] || null;
      else if (spec.type === 'lines') out[name] = input.value.split('\n').map((s) => s.trim()).filter(Boolean);
      else if (spec.type === 'number') out[name] = input.value === '' ? null : Number(input.value);
      else if (spec.type === 'datetime-local') out[name] = input.value ? new Date(input.value).toISOString() : null;
      else if (spec.type === 'select') out[name] = input.value === '' ? null : (/^\d+$/.test(input.value) && spec.numeric !== false ? Number(input.value) : input.value);
      else out[name] = input.value;
    }
    return out;
  }
  function setErrors(errors = {}) {
    let general = [];
    for (const [k, v] of Object.entries(errors)) { const msg = [].concat(v).map(String).join(' '); if (inputs[k]) showErr(k, msg); else general.push(msg); }
    return general.join(' ');
  }
  /** FormData when a file is present, otherwise a plain object (JSON). */
  function payload() {
    const v = values_(); if (!hasFile) return v;
    const fd = new FormData();
    for (const [k, x] of Object.entries(v)) { if (x === null || x === undefined || x === '') continue; if (Array.isArray(x) && inputs[k].spec.type !== 'file') x.forEach((i) => fd.append(k, i)); else fd.append(k, x === true ? 'true' : x === false ? 'false' : x); }
    return fd;
  }
  return { form, validate, values: values_, payload, setErrors, hasFile, inputs };
}
export const submitButton = (label) => el('button', { type: 'submit', class: 'btn btn-primary' }, label);
/** Wire a submit handler with disabled/loading state and server-error display. */
export function onSubmit(built, button, handler, errorHost) {
  built.form.addEventListener('submit', async (e) => {
    e.preventDefault(); if (!built.validate()) return;
    const original = button.textContent; button.disabled = true; button.textContent = 'Please wait…'; if (errorHost) errorHost.textContent = '';
    try { await handler(built.payload()); }
    catch (err) { const msg = built.setErrors(err.errors || {}); if (errorHost) { errorHost.textContent = msg || err.message; errorHost.setAttribute('role', 'alert'); } }
    finally { button.disabled = false; button.textContent = original; }
  });
}
