import { api, tokens } from './api.js';
export const ROLES = ['admin', 'teacher', 'student', 'parent'];
export const ROLE_PREFIX = { ADMIN: 'admin', TEACHER: 'teacher', STUDENT: 'student', PARENT: 'parent' };
let current = null;
export const currentUser = () => current;
export async function loadUser() {
  if (!tokens.access && !tokens.refresh) return null;
  try { current = await api.get('/auth/me/'); } catch { current = null; }
  return current;
}
export async function login(identifier, password) {
  const data = await api.post('/auth/login/', { identifier, password }, { auth: false });
  tokens.set(data.tokens); current = data.user; return data;
}
export async function register(payload) {
  const data = await api.post('/auth/register/', payload, { auth: false });
  tokens.set(data.tokens); current = data.user; return data;
}
export async function logout() {
  try { await api.post('/auth/logout/', { refresh: tokens.refresh }, { auth: false }); } catch { /* still clear locally */ }
  tokens.clear(); current = null; location.href = '/login/';
}
export const homeFor = (user) => `/${ROLE_PREFIX[user.role]}/dashboard/`;
