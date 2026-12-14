/** Live classroom: WebRTC mesh (best for small groups on a LAN) with signalling over Django Channels. */
import { api } from '../core/api.js';
import { currentUser } from '../core/auth.js';
import { el, badge, link } from '../core/utils.js';
import { icon } from '../core/icons.js';
import { page } from '../core/router.js';
import { crudPage } from '../components/crud.js';
import { emptyState, load } from '../components/loading.js';
import { toast, toastError } from '../components/toast.js';

const supported = () => !!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia && window.RTCPeerConnection && window.WebSocket);
const prefix = () => currentUser().role.toLowerCase();

export function classroomListPage() {
  const me = currentUser(); const host = el('div', { class: 'stack' });
  if (!supported()) host.append(el('div', { class: 'alert warning' }, 'This browser or connection does not support the live classroom (camera, microphone and WebRTC need a modern browser and HTTPS or localhost). Text chat inside the room may still work.'));
  const draw = () => load(list, () => api.list('/classroom/', { is_active: 'true' }), (rows) => rows.length ? el('div', { class: 'grid cols-auto' }, rows.map((r) => el('div', { class: 'card' }, icon('video'), el('h3', {}, r.title), el('p', { class: 'muted small' }, r.course_title),
    el('div', { class: 'row' }, link(`/${prefix()}/classroom/${r.id}/`, 'Join', { class: 'btn btn-primary btn-sm' }), me.role !== 'STUDENT' ? el('button', { class: 'btn btn-sm', type: 'button', onclick: async () => { await api.post(`/classroom/${r.id}/close/`); toast('Classroom closed.', 'success'); draw(); } }, 'Close') : null)))) : emptyState('No live classrooms right now', me.role === 'STUDENT' ? 'Your teacher will open one when a live lesson starts.' : 'Create one below.', null, 'video'));
  const list = el('div');
  host.append(list);
  if (me.role !== 'STUDENT') host.append(crudPage({ title: 'Open a classroom', header: false, endpoint: '/classroom/', canEdit: false, canDelete: false, searchable: false, createLabel: 'Open classroom', params: { is_active: 'true' },
    fields: [{ name: 'course', label: 'Course', type: 'select', required: true, optionsFrom: { endpoint: '/courses/', label: 'title', params: { mine: 1 } } }, { name: 'title', label: 'Title', required: true }],
    columns: [{ key: 'title', label: 'Title' }, { key: 'course_title', label: 'Course' }] }));
  draw(); return page('Live classroom', host);
}

export function classroomRoomPage({ id }) {
  const videos = el('div', { class: 'videos' }); const chat = el('div', { class: 'msgs card', style: 'min-height:160px;max-height:30dvh', 'aria-live': 'polite' }); const status = el('div', { class: 'row' }, badge('Connecting…', 'info'));
  const peers = new Map(); let ws; let local = null; let myId = null; let micOn = true; let camOn = true;
  const tile = (peerId, name, stream, muted) => { let f = videos.querySelector(`[data-peer="${peerId}"]`); if (!f) { const v = el('video', { autoplay: true, playsinline: true, muted }); f = el('figure', { 'data-peer': peerId }, v, el('figcaption', {}, name)); videos.append(f); } if (stream) f.querySelector('video').srcObject = stream; return f; };
  const send = (obj) => ws && ws.readyState === 1 && ws.send(JSON.stringify(obj));
  function makePeer(peerId, name, initiator) {
    if (peers.has(peerId)) return peers.get(peerId);
    const pc = new RTCPeerConnection({ iceServers: [] }); peers.set(peerId, pc);  // LAN-only: no STUN/TURN needed
    if (local) local.getTracks().forEach((t) => pc.addTrack(t, local));
    pc.onicecandidate = (e) => e.candidate && send({ type: 'signal', to: peerId, data: { candidate: e.candidate } });
    pc.ontrack = (e) => tile(peerId, name, e.streams[0], false);
    pc.onconnectionstatechange = () => { if (['failed', 'closed'].includes(pc.connectionState)) drop(peerId); };
    if (initiator) pc.onnegotiationneeded = async () => { try { await pc.setLocalDescription(await pc.createOffer()); send({ type: 'signal', to: peerId, data: { sdp: pc.localDescription } }); } catch { /* retry on next event */ } };
    return pc;
  }
  function drop(peerId) { const pc = peers.get(peerId); if (pc) pc.close(); peers.delete(peerId); videos.querySelector(`[data-peer="${peerId}"]`)?.remove(); }
  async function onSignal(m) {
    const pc = makePeer(m.from, m.name, false); const d = m.data || {};
    try {
      if (d.sdp) { await pc.setRemoteDescription(d.sdp); if (d.sdp.type === 'offer') { await pc.setLocalDescription(await pc.createAnswer()); send({ type: 'signal', to: m.from, data: { sdp: pc.localDescription } }); } }
      else if (d.candidate) await pc.addIceCandidate(d.candidate);
    } catch { /* ignore stale signalling */ }
  }
  async function start() {
    if (supported()) { try { local = await navigator.mediaDevices.getUserMedia({ video: true, audio: true }); tile('me', 'You', local, true); } catch { toast('Camera or microphone is blocked. You can still use text chat.', 'warning'); } }
    ws = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/ws/classroom/${id}/`);
    ws.onopen = () => status.replaceChildren(badge('Connected', 'success'));
    ws.onclose = (e) => status.replaceChildren(badge(e.code === 4403 ? 'Access denied' : 'Disconnected', 'danger'));
    ws.onmessage = (ev) => { const m = JSON.parse(ev.data);
      if (m.type === 'welcome') myId = m.peer;
      else if (m.type === 'peer_joined') { send({ type: 'hello', to: m.peer }); makePeer(m.peer, m.name, false); }
      else if (m.type === 'hello') makePeer(m.from, m.name, true);
      else if (m.type === 'signal') onSignal(m);
      else if (m.type === 'peer_left') drop(m.peer);
      else if (m.type === 'chat') { chat.append(el('div', { class: `bubble ${m.peer === myId ? 'mine' : ''}` }, el('small', {}, m.name), m.text)); chat.scrollTop = chat.scrollHeight; } };
  }
  function leave() { peers.forEach((_, k) => drop(k)); if (ws) ws.close(); if (local) local.getTracks().forEach((t) => t.stop()); }
  window.addEventListener('rl:route', leave, { once: true });
  const toggle = (kind) => { if (!local) return; const tracks = kind === 'mic' ? local.getAudioTracks() : local.getVideoTracks(); const on = kind === 'mic' ? (micOn = !micOn) : (camOn = !camOn); tracks.forEach((t) => { t.enabled = on; }); render(); };
  const input = el('input', { type: 'text', maxlength: 500, 'aria-label': 'Chat message', placeholder: 'Type a message…', style: 'flex:1;min-height:44px;padding:.4rem .7rem' });
  const form = el('form', { class: 'row', onsubmit: (e) => { e.preventDefault(); if (input.value.trim()) { send({ type: 'chat', text: input.value.trim() }); input.value = ''; } } }, input, el('button', { class: 'btn btn-primary', type: 'submit' }, 'Send'));
  const controls = el('div', { class: 'row' });
  function render() { controls.replaceChildren(el('button', { class: 'btn', type: 'button', onclick: () => toggle('mic'), 'aria-pressed': String(!micOn) }, micOn ? 'Mute' : 'Unmute'), el('button', { class: 'btn', type: 'button', onclick: () => toggle('cam'), 'aria-pressed': String(!camOn) }, camOn ? 'Camera off' : 'Camera on'),
    link(`/${prefix()}/classroom/`, 'Leave', { class: 'btn btn-danger' })); }
  render(); start();
  return page('Classroom', status, !supported() ? el('div', { class: 'alert warning' }, 'Your browser does not support video calls here; use text chat.') : null, videos, controls, chat, form);
}
