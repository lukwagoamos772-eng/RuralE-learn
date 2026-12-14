import { el } from '../core/utils.js';
const COLORS = ['var(--color-primary)', 'var(--color-secondary)', 'var(--color-accent)', 'var(--color-success)', 'var(--color-danger)', 'var(--color-info)'];
/** Accessible horizontal bar chart. data: [{label,value}] */
export function barChart(data, { max, unit = '' } = {}) {
  const top = max || Math.max(1, ...data.map((d) => d.value));
  if (!data.length) return el('p', { class: 'muted' }, 'No data yet.');
  return el('div', { class: 'bars', role: 'list' }, data.map((d) => {
    const fill = el('div', { class: 'fill' }); requestAnimationFrame(() => { fill.style.width = `${(100 * d.value) / top}%`; });
    return el('div', { class: 'bar-row', role: 'listitem' }, el('span', {}, d.label), el('div', { class: 'track', 'aria-hidden': 'true' }, fill), el('b', {}, `${d.value}${unit}`));
  }));
}
export function donutChart(data) {
  const total = data.reduce((s, d) => s + d.value, 0);
  if (!total) return el('p', { class: 'muted' }, 'No data yet.');
  const R = 52, C = 2 * Math.PI * R; let offset = 0;
  const NS = 'http://www.w3.org/2000/svg'; const svg = document.createElementNS(NS, 'svg'); svg.setAttribute('viewBox', '0 0 140 140'); svg.setAttribute('aria-hidden', 'true');
  const circles = data.map((d, i) => {
    const c = document.createElementNS(NS, 'circle'); c.setAttribute('cx', 70); c.setAttribute('cy', 70); c.setAttribute('r', R);
    c.style.stroke = COLORS[i % COLORS.length]; c.style.strokeDasharray = `0 ${C}`; c.style.strokeDashoffset = -offset; svg.append(c);
    const len = (C * d.value) / total; offset += len; requestAnimationFrame(() => { c.style.strokeDasharray = `${len} ${C - len}`; }); return c;
  });
  void circles;
  return el('div', { class: 'donut', role: 'img', 'aria-label': data.map((d) => `${d.label}: ${d.value}`).join(', ') }, svg,
    el('ul', { class: 'legend' }, data.map((d, i) => el('li', {}, el('i', { style: `background:${COLORS[i % COLORS.length]}` }), `${d.label}: ${d.value}`))));
}
