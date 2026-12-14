/** Client-side validation. The backend validates everything again; this only improves UX. */
export function validateField(input) {
  const v = input.type === 'file' ? (input.files && input.files.length ? 'x' : '') : String(input.value || '').trim();
  if (input.required && !v) return 'This field is required.';
  if (input.type === 'email' && v && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(v)) return 'Enter a valid email address.';
  if (input.minLength > 0 && v && v.length < input.minLength) return `Use at least ${input.minLength} characters.`;
  if (input.type === 'number' && v) {
    const n = Number(v);
    if (input.min !== '' && n < Number(input.min)) return `Must be at least ${input.min}.`;
    if (input.max !== '' && n > Number(input.max)) return `Must be at most ${input.max}.`;
  }
  return '';
}
