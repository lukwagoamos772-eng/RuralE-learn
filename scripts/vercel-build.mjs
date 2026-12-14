/**
 * Builds the Vercel Build Output API v3 bundle from frontend/ with optional
 * edge proxy routes to BACKEND_URL (Django + Supabase).
 */
import fs from 'node:fs';
import path from 'node:path';

const root = process.cwd();
const srcDir = path.join(root, 'frontend');
const outDir = path.join(root, '.vercel', 'output');
const staticDir = path.join(outDir, 'static');

fs.rmSync(outDir, { recursive: true, force: true });
fs.mkdirSync(staticDir, { recursive: true });
fs.cpSync(srcDir, staticDir, {
  recursive: true,
  filter: (src) => path.relative(srcDir, src).split(path.sep)[0] !== 'tests',
});

const backend = (process.env.BACKEND_URL || '').trim().replace(/\/+$/, '');
if (backend && !/^https?:\/\//i.test(backend)) {
  throw new Error('BACKEND_URL must start with http:// or https://');
}

const routes = [];

if (backend) {
  routes.push(
    { src: '^/api/(.*)$', dest: `${backend}/api/$1` },
    { src: '^/files/(.*)$', dest: `${backend}/files/$1` },
    { src: '^/django-admin/(.*)$', dest: `${backend}/django-admin/$1` },
  );
} else {
  console.warn('Notice: BACKEND_URL is not set. Deploying frontend static pages only; set BACKEND_URL in Vercel Environment Variables to proxy /api and /files to your Django + Supabase backend.');
}

routes.push(
  { src: '^/service-worker\\.js$', headers: { 'Service-Worker-Allowed': '/', 'Cache-Control': 'no-cache' }, continue: true },
  { src: '^/ui/(.*)$', dest: '/$1' },
  { src: '^/(css|js|assets)/.*$', headers: { 'Cache-Control': 'public, max-age=3600' }, continue: true },
  { handle: 'filesystem' },
  { src: '^/about/?$', dest: '/about.html' },
  { src: '^/contact/?$', dest: '/contact.html' },
  { src: '^/faq/?$', dest: '/faq.html' },
  { src: '^/terms/?$', dest: '/terms.html' },
  { src: '^/privacy/?$', dest: '/privacy.html' },
  { src: '^/offline/?$', dest: '/offline.html' },
  { src: '^/login/?$', dest: '/auth/login.html' },
  { src: '^/register/?$', dest: '/auth/register.html' },
  { src: '^/forgot-password/?$', dest: '/auth/forgot_password.html' },
  { src: '^/reset-password/?$', dest: '/auth/reset_password.html' },
  { src: '^/verify-email/?$', dest: '/auth/verify_email.html' },
  { src: '^/verify-certificate/.*$', dest: '/verify.html' },
  { src: '^/(admin|teacher|student|parent|courses|library|communication|reports)(?:/.*)?$', dest: '/app.html' },
  { src: '^/.*$', status: 404, dest: '/errors/404.html' },
);

fs.writeFileSync(path.join(outDir, 'config.json'), JSON.stringify({ version: 3, routes }, null, 2));
console.log(`Built Vercel frontend output (${backend ? `proxying /api & /files -> ${backend}` : 'static only'})`);
