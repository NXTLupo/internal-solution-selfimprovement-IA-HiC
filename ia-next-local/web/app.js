// IA Next workspace. Vanilla ES module, no framework.
// Security rules kept everywhere below:
//  - every piece of model, web or upload text is set with textContent (the h() helper), or rendered through
//    renderMarkdown, which escapes HTML first; innerHTML is only ever assigned renderMarkdown output;
//  - a prototype is only ever shown through /api/tasks/{id}/view, the server's wrapper page, which loads the
//    prototype document in its own iframe sandboxed to allow-scripts (no same-origin). The wrapper itself is
//    server-written HTML and is framed here without a sandbox, because the prototype's CSP
//    (frame-ancestors 'self') refuses to render under an opaque-origin ancestor. Journey maps, decks and
//    social exhibits (no scripts) are framed with an empty sandbox. No model-written page ever gets
//    same-origin rights.
import { renderMarkdown } from './md.js';
import * as P from './plain.js';
import { initStudio, refreshStudio, showSources, selection as sourceSelection } from './studio.js';
import { initPacks, openPacks, packsLabel, refreshPacks, selectedPacks } from './packs.js';
import { initEngagements, openManager, openSettings, setBrandChoices } from './engagements.js';
import { initMake, openMake } from './make.js';
import { initOrchestra, taskFlow, turnScene, turnSteps } from './orchestra.js';
import { initPlan, planCard } from './plan.js';
import { initLooks, openLooks } from './looks.js';
import { initMindTree, mindTree } from './mindtree.js';
import { ASK_EXAMPLES, ASK_PARTS, CAPS, DOCS, OPTIONS, coach, docAsk } from './catalog.js';

const SVGNS = 'http://www.w3.org/2000/svg';
const KEYBOARD = window.matchMedia('(hover: hover) and (pointer: fine)').matches;   // Tab hints only where Tab exists
const $ = (sel, root = document) => root.querySelector(sel);

// ---- diagrams in replies (16 Nov audit: #diagram and #mindmap printed raw Mermaid) ---------------------------
// md.js turns a ```mermaid block into <pre class="mermaid"> (escaped text). The bundled Mermaid library is loaded
// only when such a block appears, runs with securityLevel "strict", and draws each block once it is in the page.
// A block that will not draw shows its source instead of an empty frame.
let mermaidReady = null;
function loadMermaid() {
  if (!mermaidReady) {
    mermaidReady = new Promise((resolve, reject) => {
      const s = document.createElement('script');
      s.src = '/static/vendor/mermaid.min.js';
      s.onload = () => {
        window.mermaid.initialize({
          startOnLoad: false, securityLevel: 'strict', theme: 'base',
          themeVariables: { primaryColor: '#EBF7F8', primaryBorderColor: '#115054', primaryTextColor: '#141414',
            lineColor: '#115054', secondaryColor: '#F4F4EF', tertiaryColor: '#FFFFFF', fontFamily: 'Archivo, Arial, sans-serif' },
          flowchart: { curve: 'basis', htmlLabels: false },
        });
        resolve(window.mermaid);
      };
      s.onerror = () => { mermaidReady = null; reject(new Error('mermaid did not load')); };
      document.head.append(s);
    });
  }
  return mermaidReady;
}
const PENDING_DIAGRAM = 'pre.mermaid:not([data-processed]):not([data-drawing])';
async function drawDiagrams() {
  const nodes = [...document.querySelectorAll(PENDING_DIAGRAM)];
  if (!nodes.length) return;
  nodes.forEach((n) => n.setAttribute('data-drawing', ''));
  let m;
  try { m = await loadMermaid(); } catch { nodes.forEach((n) => n.closest('.md-diagram')?.classList.add('md-diagram--failed')); return; }
  for (const n of nodes) {
    try { await m.run({ nodes: [n] }); }
    catch { n.closest('.md-diagram')?.classList.add('md-diagram--failed'); }
  }
}
new MutationObserver(() => { if (document.querySelector(PENDING_DIAGRAM)) drawDiagrams(); })
  .observe(document.documentElement, { childList: true, subtree: true });

// ---- small helpers -------------------------------------------------------------------------------
function h(tag, props, ...kids) {
  const el = document.createElement(tag);
  if (props) {
    for (const [k, v] of Object.entries(props)) {
      if (v == null || v === false) continue;
      if (k === 'class') el.className = v;
      else if (k === 'text') el.textContent = v;
      else if (k === 'md') el.innerHTML = renderMarkdown(v);       // escaped by the renderer
      else if (k.startsWith('on') && typeof v === 'function') el.addEventListener(k.slice(2), v);
      else el.setAttribute(k, v === true ? '' : String(v));
    }
  }
  for (const kid of kids.flat(Infinity)) {
    if (kid == null || kid === false) continue;
    el.append(kid instanceof Node ? kid : document.createTextNode(String(kid)));
  }
  return el;
}

function icon(name, cls = '') {
  const s = document.createElementNS(SVGNS, 'svg');
  s.setAttribute('class', `ic ${cls}`.trim());
  s.setAttribute('aria-hidden', 'true');
  s.setAttribute('focusable', 'false');
  const u = document.createElementNS(SVGNS, 'use');
  u.setAttribute('href', `#i-${name}`);
  s.append(u);
  return s;
}

// The presence mark: the agent (core) with its studio of specialists (satellites).
function presenceEl({ live = false, dark = false, still = false, state = 'idle' } = {}) {
  const s = document.createElementNS(SVGNS, 'svg');
  s.setAttribute('viewBox', '0 0 64 64');
  s.setAttribute('class', `presence${dark ? ' presence--dark' : ''}${still ? ' presence--static' : ''}`);
  s.setAttribute('aria-hidden', 'true');
  s.dataset.state = state;
  if (live) s.dataset.live = '1';
  const mk = (tag, attrs) => { const e = document.createElementNS(SVGNS, tag); for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v); return e; };
  s.append(mk('circle', { class: 'orbit', cx: 32, cy: 32, r: 22 }));
  const g = mk('g', { class: 'sats' });
  for (let i = 0; i < 8; i++) {
    const a = (i * 45 - 90) * Math.PI / 180;
    const c = mk('circle', { class: 'sat', cx: (32 + 22 * Math.cos(a)).toFixed(2), cy: (32 + 22 * Math.sin(a)).toFixed(2), r: 3.3 });
    c.style.setProperty('--i', String(i));
    g.append(c);
  }
  s.append(g, mk('circle', { class: 'core', cx: 32, cy: 32, r: 9.5 }));
  return s;
}

class ApiError extends Error {
  constructor(status, body) { super(String(body || '')); this.status = status; }
}

async function api(path, opts = {}) {
  const init = { method: opts.method || 'GET', headers: {} };
  if (opts.json !== undefined) { init.headers['Content-Type'] = 'application/json'; init.body = JSON.stringify(opts.json); }
  let r;
  try { r = await fetch(path, init); } catch (e) { throw new ApiError(0, e.message); }
  const ct = r.headers.get('content-type') || '';
  const body = ct.includes('application/json') ? await r.json().catch(() => ({})) : await r.text();
  if (!r.ok) throw new ApiError(r.status, typeof body === 'string' ? body : (body.detail || JSON.stringify(body)));
  return body;
}

const LS = {
  get(k, d) { try { const v = localStorage.getItem(`ianext.${k}`); return v == null ? d : JSON.parse(v); } catch { return d; } },
  set(k, v) { try { localStorage.setItem(`ianext.${k}`, JSON.stringify(v)); } catch { /* storage unavailable */ } },
  del(k) { try { localStorage.removeItem(`ianext.${k}`); } catch { /* storage unavailable */ } },
};

let toastTimer = null;
function toast(text, action) {
  const t = $('#toast');
  t.replaceChildren(document.createTextNode(text));
  if (action) {
    t.append(h('button', { class: 'toast__act', type: 'button', onclick: () => { t.hidden = true; action.run(); } }, action.label));
  }
  t.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { t.hidden = true; }, action ? 7000 : 4200);
}

function started(e) {
  const d = e && e.created ? new Date(e.created * 1000) : null;
  return d ? `started ${d.toLocaleDateString(undefined, { month: 'short', day: 'numeric' })}` : '';
}

function plural(n, one, many) { return `${n} ${n === 1 ? one : (many || `${one}s`)}`; }
function isView(url) { return typeof url === 'string' && /^\/api\/engagements\/[A-Za-z0-9_-]+\/files\/results\/(images|videos)\/[A-Za-z0-9_.-]+$/.test(url); }

// ---- state ---------------------------------------------------------------------------------------
const saved = LS.get('conv', null);
const S = {
  conv: saved && saved.id ? saved.id : null,
  items: saved && Array.isArray(saved.items) ? saved.items : [],
  focus: LS.get('focus', null),
  engs: [], engById: new Map(),
  tasks: [], full: new Map(),
  approvals: [], threshold: 3,
  digest: null, digestIds: { key: '', finished: [], failed: [] },
  spend: null, media: new Map(),
  busy: false, lastEvent: 0, liveBox: null,
  rated: LS.get('rated', {}),
  notes: LS.get('notes', []),
  showHidden: !!LS.get('showHidden', false),
  hiddenCount: 0,
  recentSig: '', engSig: '', bandSig: '',
  reports: new Map(),
};

// The conversation is kept in this browser and on the server, so a past conversation can be reopened from any
// browser and the agent can pick it up after a restart (Part 1: past conversations could not be reopened).
let remoteSave = null;
function saveConversation() {
  LS.set('conv', { id: S.conv, items: S.items.slice(-60) });
  if (!S.conv) return;
  clearTimeout(remoteSave);
  const cid = S.conv;
  const items = S.items.slice(-60);
  remoteSave = setTimeout(() => {
    api(`/api/conversations/${encodeURIComponent(cid)}/items`, { method: 'PUT', json: { items } }).catch(() => { /* kept locally */ });
  }, 1200);
}

// The engagement a saved conversation worked in: the latest attached file or piece of work that names one.
function conversationEngagement(items) {
  for (const it of [...items].reverse()) {
    const f = it.type === 'files' && (it.files || []).find((x) => x.engagement_id);
    if (f) return f.engagement_id;
    for (const id of [...((it.rec && it.rec.started) || []), ...((it.rec && it.rec.tasks) || [])]) {
      const task = S.full.get(id) || S.tasks.find((x) => x.id === id);
      if (task && task.engagement_id) return task.engagement_id;
    }
  }
  return null;
}

async function reopenConversation(cid) {
  try {
    const c = await api(`/api/conversations/${encodeURIComponent(cid)}`);
    S.conv = c.id;
    S.items = Array.isArray(c.items) ? c.items : [];
    const eid = conversationEngagement(S.items);
    if (eid && S.engById.has(eid) && eid !== S.focus) setFocus(eid);
    LS.set('conv', { id: S.conv, items: S.items.slice(-60) });
    closeSheet();
    if (S.items.length) renderThread(); else showView();
    updateConvCost();
    $('#input').focus();
  } catch {
    toast('That conversation could not be opened.');
  }
}

// ---- notes for the agent (enhancement plan B6) ------------------------------------------------------
// Things that happen in the workspace outside the conversation (an upload that failed, an approval decided on a card,
// work that finished or was stopped, a video made after approval) ride with the next message, so the agent never
// analyses another file after a refused upload or says nothing was made when a video is ready.
function noteForAgent(text) {
  const t = String(text || '').replace(/\s+/g, ' ').trim().slice(0, 300);
  if (!t) return;
  S.notes = [...(S.notes || []), t].slice(-8);
  LS.set('notes', S.notes);
}

const PAGE_OPENED = Date.now() / 1000 - 5;      // server event times are seconds; a little slack for clock skew

// Media made in the background joins the saved conversation, so it is still there after a reload.
function addMediaItem(kind, view, label) {
  if (!isView(view)) return;
  if (S.items.some((i) => i.type === 'agent' && i.rec && (i.rec.media || []).some((m) => m.view === view))) return;
  pushItem({ type: 'agent', rec: { reply: '', chips: [{ tool: 'media', text: label, tone: 'ok' }], tasks: [], approvals: [],
    media: [{ kind, view }], work: [], changed: [], raw: '' } });
  noteForAgent(`${label}: ${view.split('/files/')[1]}`);
}

// ---- watchers: every visible task card and work card follows its task ----------------------------
const watchers = new Map();          // task id -> Set of { el, paint, born }

function watch(tid, el, paint) {
  if (!watchers.has(tid)) watchers.set(tid, new Set());
  watchers.get(tid).add({ el, paint, born: Date.now() });
  const t = S.full.get(tid);
  if (t) paint(t);
  else fetchTask(tid);
}

const inflight = new Map();
function fetchTask(tid) {
  if (inflight.has(tid)) return inflight.get(tid);
  const p = api(`/api/tasks/${encodeURIComponent(tid)}`)
    .then((t) => { setTask(t); return t; })
    .catch((e) => { if (e.status === 404) dropWatchers(tid); return null; })
    .finally(() => inflight.delete(tid));
  inflight.set(tid, p);
  return p;
}

// A finished task changed in place (a deck re-rendered in another brand): forget the cached copy, let every card
// showing it repaint, and fetch it again.
function refreshTask(tid) {
  S.full.delete(tid);
  document.querySelectorAll(`[data-task="${CSS.escape(tid)}"]`).forEach((el) => { delete el.dataset.painted; });
  return fetchTask(tid);
}

function dropWatchers(tid) {
  for (const w of watchers.get(tid) || []) {
    if (w.el.isConnected && w.el.classList.contains('task')) {
      w.el.replaceChildren(h('p', { class: 'task__outcome', text: 'This work is no longer available.' }));
    }
  }
  watchers.delete(tid);
}

function setTask(t) {
  const prev = S.full.get(t.id);
  S.full.set(t.id, t);
  const set = watchers.get(t.id);
  if (set) {
    for (const w of [...set]) {
      if (!w.el.isConnected && Date.now() - w.born > 8000) { set.delete(w); continue; }
      w.paint(t);
    }
  }
  if (prev && !P.isTerminal(prev.status) && P.isTerminal(t.status)) onTaskFinished(t);
  updateRoster();
  updatePresence();
}

async function pollTasks() {
  const ids = new Set();
  for (const [tid, set] of watchers) {
    const t = S.full.get(tid);
    if (set.size && (!t || !P.isTerminal(t.status))) ids.add(tid);
  }
  for (const row of S.tasks) if (!P.isTerminal(row.status)) ids.add(row.id);
  await Promise.all([...ids].map(fetchTask));
}

function onTaskFinished(t) {
  const k = P.kindOfTask(t);
  const how = t.status === 'done' ? 'finished' : t.status === 'stopped' ? 'was stopped by the person' : 'did not finish';
  noteForAgent(`${k.label} [${t.id}] ${how}${t.status === 'done' && t.summary ? `: ${t.summary}` : t.error ? `: ${t.error}` : ''}`);
  toast(t.status === 'done' ? `${k.ready}: ${P.taskTitle(t, S.engById.get(t.engagement_id))}` : P.failure(t));
  refreshAll();
}

// ---- presence and status ---------------------------------------------------------------------------
function runningTasks() {
  const ids = new Set();
  for (const row of S.tasks) if (!P.isTerminal(row.status)) ids.add(row.id);
  for (const t of S.full.values()) {
    if (!P.isTerminal(t.status)) ids.add(t.id);
    else ids.delete(t.id);
  }
  return ids.size;
}

// What this conversation has cost so far: its answers plus the work it started (the Today chip is studio-wide).
function updateConvCost() {
  let usd = 0;
  const ids = new Set();
  for (const it of S.items) {
    if (it.type !== 'agent') continue;
    usd += Number(it.usd) || 0;
    for (const id of (it.rec && it.rec.started) || []) ids.add(id);
  }
  for (const id of ids) {
    const t = S.full.get(id) || S.tasks.find((x) => x.id === id);
    usd += Number(t && t.spent_usd) || 0;
  }
  const box = $('#convCost');
  if (!box) return;
  box.hidden = !S.items.length;
  $('#convCostUsd').textContent = P.usd(usd);
}

function updatePresence() {
  updateConvCost();
  const n = runningTasks();
  const state = S.busy ? 'thinking' : n ? 'working' : 'idle';
  document.querySelectorAll('.presence[data-live]').forEach((p) => { p.dataset.state = state; });
  $('#statusWord').textContent = S.busy ? 'Thinking' : n ? `Working on ${plural(n, 'task')}` : 'Ready';
  const heroState = $('#heroState');
  if (heroState) heroState.textContent = S.busy ? 'Thinking.' : n ? `Working on ${plural(n, 'task')}.` : 'Ready.';
}

function updateRoster() {
  const live = new Set();
  for (const t of S.full.values()) {
    if (t.status !== 'running') continue;
    for (const n of t.nodes || []) if (n.state === 'running') live.add(n.specialist);
  }
  document.querySelectorAll('.roster__item').forEach((li) => { li.dataset.live = live.has(li.dataset.specialist) ? '1' : '0'; });
}

function tickClocks() {
  const now = Date.now() / 1000;
  document.querySelectorAll('[data-since]').forEach((el) => { el.textContent = P.duration(now - Number(el.dataset.since)); });
}

// ---- rail: engagements and focus ----------------------------------------------------------------
function renderRail() {
  const counts = new Map();
  for (const t of S.tasks) counts.set(t.engagement_id, (counts.get(t.engagement_id) || 0) + 1);
  const sig = JSON.stringify([S.focus, S.showHidden, S.hiddenCount, S.engs.map((e) => [e.id, e.title, e.hidden, counts.get(e.id) || 0])]);
  if (sig === S.engSig) return;
  S.engSig = sig;
  const list = $('#engList');
  // C6: engagements made by automated checks, or hidden by the person, stay out of the list until asked for
  const toggle = S.hiddenCount ? h('li', null, h('button', {
    class: 'englist__toggle', type: 'button', 'aria-pressed': String(!!S.showHidden),
    onclick: () => { S.showHidden = !S.showHidden; LS.set('showHidden', S.showHidden); refreshEngagements(); },
    text: S.showHidden ? 'Leave out hidden engagements' : `Show ${plural(S.hiddenCount, 'hidden engagement', 'hidden engagements')}`,
  })) : null;
  const everything = h('li', { class: 'englist__row' }, h('button', { class: 'eng eng--all', type: 'button', onclick: () => { openEngagement(null); closeRail(); } },
    h('span', { class: 'eng__title', text: 'Everything' }), h('span', { class: 'eng__meta', text: 'All work and chats' })));
  if (!S.engs.length) {
    list.replaceChildren(everything, h('li', { class: 'englist__empty', text: 'No engagements yet. Your first request or upload starts one.' }), ...(toggle ? [toggle] : []));
    return;
  }
  list.replaceChildren(everything, ...S.engs.map((e) => {
    const n = e.task_count ?? (counts.get(e.id) || 0);
    const title = e.title || 'Untitled engagement';
    return h('li', { class: `englist__row${e.hidden ? ' englist__row--hidden' : ''}` }, h('button', {
      class: 'eng', type: 'button', 'aria-pressed': String(S.focus === e.id), 'data-eng': e.id,
      onclick: () => { openEngagement(e.id); closeRail(); },
    }, h('span', { class: 'eng__title', text: title }),
    h('span', { class: 'eng__meta', text: (e.hidden ? 'Hidden. ' : '') + [n ? plural(n, 'piece of work', 'pieces of work') : 'No work yet', started(e)].filter(Boolean).join(' · ') })));
  }), ...(toggle ? [toggle] : []));
}

// Field test 23 Nov (Gap 3): an engagement can be renamed at any time, from its sheet.
async function renameEngagement(e) {
  const title = window.prompt('Name this engagement', e.title || '');
  if (title === null || !title.trim() || title.trim() === e.title) return;
  try {
    await api(`/api/engagements/${encodeURIComponent(e.id)}/rename`, { method: 'POST', json: { title: title.trim() } });
    await refreshEngagements();
    renderFocus();
    toast('Renamed.');
  } catch (err) {
    toast((err && err.message) || 'That did not work. Try again.');
  }
}

async function hideEngagement(eid, hidden) {
  try {
    await api(`/api/engagements/${encodeURIComponent(eid)}/hidden`, { method: 'POST', json: { hidden } });
    if (hidden && S.focus === eid && !S.showHidden) setFocus(null);
    await refreshEngagements();
    toast(hidden ? 'Hidden from the list. Nothing was deleted.' : 'Back in the list.',
      hidden ? { label: 'Undo', run: () => hideEngagement(eid, false) } : null);
  } catch {
    toast('That did not work. Try again.');
  }
}

function setFocus(eid) {
  S.focus = eid && S.engById.has(eid) ? eid : null;
  if (S.focus) LS.set('focus', S.focus); else LS.del('focus');
  S.engSig = '';
  renderRail();
  renderFocus();
  refreshStudio(S.focus);
  refreshPacks();                                  // each engagement keeps its own data packs
  updateCoach();
}

const DEFAULT_PLACEHOLDER = 'Ask a question, or describe the work you need';

function renderFocus() {
  // The engagement a request is for is shown and chosen in the message box (owner, 2026-11-19: "make it easy to
  // select/specify engagements to associate with deliverables/artifacts"); the top-bar chip it replaced is gone.
  const e = S.focus && S.engById.get(S.focus);
  const input = $('#input');
  const label = $('#engBtnLabel');
  $('#focusBox').replaceChildren();
  if (label) {
    label.textContent = e ? e.title : 'New engagement';
    $('#engBtn').setAttribute('aria-pressed', String(!!e));
    $('#engBtn').title = e ? `Requests and new work go to ${e.title}. Click to change.` : 'IA Next starts a new engagement from your request. Click to choose one.';
  }
  input.placeholder = e ? `Ask about ${e.title}, or start new work in it` : DEFAULT_PLACEHOLDER;
}

// Choosing the engagement for a request: pick one, search, or start a new one with a name. It opens in the
// right-hand flyout like every panel; choosing sets the focus, which every message and every new piece of work uses.
function openEngagementPicker() {
  const counts = new Map();
  for (const x of S.tasks) counts.set(x.engagement_id, (counts.get(x.engagement_id) || 0) + 1);
  const choose = (eid) => {
    setFocus(eid);
    closeSheet();
    const e = eid && S.engById.get(eid);
    toast(e ? `New requests go to ${e.title}.` : 'IA Next will start a new engagement from your next request.');
    $('#input').focus();
  };
  const name = h('input', { class: 'enpick__name', type: 'text', placeholder: 'Name a new engagement', maxlength: '120', 'aria-label': 'Name a new engagement' });
  const create = async () => {
    const title = name.value.trim();
    // field test 23 Nov (U6): Create with an empty name did nothing and said nothing
    if (title.length < 3) { name.focus(); toast('Give the engagement a name of at least three letters, then press Create.'); return; }
    try {
      const r = await api('/api/engagements', { method: 'POST', json: { title, objective: title } });
      await refreshEngagements();
      choose(r.id);
    } catch { toast('The engagement could not be created. Try again.'); }
  };
  name.addEventListener('keydown', (ev) => { if (ev.key === 'Enter') { ev.preventDefault(); create(); } });
  const list = h('div', { class: 'enpick__list', role: 'listbox', 'aria-label': 'Engagements' });
  const filter = h('input', { class: 'packpanel__filter', type: 'search', placeholder: 'Search engagements', 'aria-label': 'Search engagements' });
  const row = (label, meta, on, go, extra = '') => h('button', { class: `enpick__row${extra}${on ? ' is-on' : ''}`, type: 'button', role: 'option', 'aria-selected': String(on), onclick: go },
    h('span', { class: 'enpick__dot', 'aria-hidden': 'true' }),
    h('span', { class: 'enpick__main' }, h('span', { class: 'enpick__title', text: label }), h('span', { class: 'enpick__meta', text: meta })));
  const paint = () => {
    const q = filter.value.trim().toLowerCase();
    const rows = S.engs.filter((e) => !q || (e.title || '').toLowerCase().includes(q));
    list.replaceChildren(...(rows.length
      ? rows.map((e) => { const n = e.task_count ?? (counts.get(e.id) || 0); return row(e.title || 'Untitled engagement', [n ? plural(n, 'piece of work', 'pieces of work') : 'No work yet', started(e)].filter(Boolean).join(' · '), S.focus === e.id, () => choose(e.id)); })
      : [h('p', { class: 'packpanel__empty', text: 'No engagement matches that.' })]));
  };
  filter.addEventListener('input', paint);
  paint();
  openSheet({ title: 'Engagement', sub: 'Answers and new work use the files and findings of the engagement you choose.', body: h('div', { class: 'panel enpick' },
    h('button', { class: 'linkbtn', type: 'button', onclick: openManager }, 'Manage engagements: settings, tags, archive, merge'),
    h('div', { class: 'enpick__new' },
      row('New engagement, named from my request', 'IA Next starts one when the work begins', !S.focus, () => choose(null), ' enpick__auto'),
      h('div', { class: 'enpick__create' }, name, h('button', { class: 'btn btn--ink', type: 'button', onclick: create }, 'Create'))),
    filter, list) });
  setTimeout(() => filter.focus(), 0);
}

// ---- an engagement's flyout: its work, its chats and its files, in one place (owner, 2026-11-19: conversations,
// engagements and work were three confusing places). With no engagement it shows everything. Every panel in IA Next
// opens as this right-hand flyout.
// An engagement merged into another shows under the one that remains (Gap 3); its own id still serves its files.
function homeOf(eid) { return (S.mergedInto && S.mergedInto.get(eid)) || eid; }
function engagementOfItem(i) {
  if (i.type === 'media') return homeOf(i.eid);
  const t = S.full.get(i.key) || S.tasks.find((x) => x.id === i.key);
  return t ? homeOf(t.engagement_id) : null;
}

async function chatsPane(eid) {
  let list = [];
  try { list = (await api('/api/conversations')).conversations || []; } catch {
    return h('div', { class: 'empty' }, h('p', { text: 'The chats could not be loaded. Try again in a moment.' }));
  }
  const mine = eid ? list.filter((c) => (c.engagements || []).some((x) => homeOf(x) === eid)) : list;
  if (!mine.length) return h('div', { class: 'empty' }, h('p', { text: eid ? 'No chats in this engagement yet.' : 'No chats yet.' }));
  return h('ul', { class: 'convlist' }, mine.map((c) => {
    const where = !eid && (c.engagements || [])[0] && S.engById.get(c.engagements[0]);
    return h('li', null, h('button', { class: `convrow${c.id === S.conv ? ' convrow--current' : ''}`, type: 'button', onclick: () => reopenConversation(c.id) },
      h('span', { class: 'convrow__title', text: c.title || 'Untitled chat' }),
      h('span', { class: 'convrow__meta', text: [c.id === S.conv ? 'Open now' : P.ago(c.updated), plural(c.items, 'message'), where ? where.title : ''].filter(Boolean).join(' · ') })));
  }));
}

async function openEngagement(eid, tab = 'work') {
  const e = eid ? S.engById.get(eid) : null;
  if (eid && !e) return;
  if (e && S.focus !== eid) setFocus(eid);
  const tabsDef = e ? [['work', 'Work'], ['chats', 'Chats'], ['files', 'Files']] : [['work', 'Work'], ['chats', 'Chats']];
  const pane = h('div', { class: 'flypane' });
  const show = async (id) => {
    tabs.querySelectorAll('.ftab').forEach((b) => b.setAttribute('aria-selected', String(b.dataset.tab === id)));
    if (id === 'work') {
      const items = workItems().filter((i) => !eid || engagementOfItem(i) === eid);
      pane.replaceChildren(items.length ? h('div', { class: 'workgrid' }, items.map(workCard))
        : h('div', { class: 'empty' }, h('p', { text: 'No work yet. Ask for a report, a deck or a map and it appears here.' })),
      recentlyDeletedEl(eid));                    // (28 Nov) restore, or delete for good
    } else if (id === 'chats') {
      pane.replaceChildren(h('p', { class: 'panel__sub', text: 'Loading.' }));
      pane.replaceChildren(await chatsPane(eid));
    } else if (id === 'files') {
      pane.replaceChildren(h('div', { id: 'srcPane', 'data-eid': eid }, h('p', { class: 'panel__sub', text: 'Loading the files.' })));
      showSources(eid);
    }
  };
  const tabs = h('div', { class: 'ftabs', role: 'tablist' }, tabsDef.map(([id, label]) => h('button', {
    class: 'ftab', type: 'button', role: 'tab', 'data-tab': id, onclick: () => show(id) }, label)));
  const actions = e ? [
    h('button', { class: 'btn btn--quiet', type: 'button', onclick: () => openSettings(e.id) }, 'Settings'),
    h('button', { class: 'btn btn--quiet', type: 'button', onclick: () => { closeSheet(); hideEngagement(e.id, !e.hidden); } }, e.hidden ? 'Show in the list' : 'Hide from the list'),
    h('button', { class: 'btn btn--quiet', type: 'button', onclick: () => { closeSheet(); setFocus(null); } }, 'Stop focusing')] : [];
  openSheet({ title: e ? e.title : 'Everything', size: 'work', actions, body: h('div', { class: 'flyout' }, tabs, pane) });
  show(tabsDef.some(([id]) => id === tab) ? tab : 'work');
}

function openRail() { $('#rail').classList.add('is-open'); $('#railScrim').hidden = false; $('#menuBtn').setAttribute('aria-expanded', 'true'); }
function closeRail() { $('#rail').classList.remove('is-open'); $('#railScrim').hidden = true; $('#menuBtn').setAttribute('aria-expanded', 'false'); }

// ---- home ----------------------------------------------------------------------------------------
// Minimal, with detail on demand (owner, 2026-11-19: "too wordy"; "don't show everything at once, have elegant panels
// that provide on demand expanded information"). The page shows one question, one group of capability tiles at a time
// (Gather, Make, Keep), and two quiet links. Choosing a tile opens a panel with what it does, who does it and its
// example requests; "How to ask" and "Where the evidence comes from" open side panels. Everything reads catalog.js.

const HOME = { tab: 'make' };

function openCapability(it, g) {
  openSheet({ title: it.title, sub: it.desc, body: capDetail(it, g, () => closeSheet()) });
}

// One panel per capability, shared by the home tiles and the composer's Make menu: what it does, who does it, its
// steering options (the old Studio tiles' choices) with Start, and example requests. `done` closes whatever opened it.
function capDetail(it, g, done = () => {}) {
  const fill = (text) => { done(); fillComposer(text); };
  const ask = (text, label, sendNow) => h('button', { class: 'exask', type: 'button',
    onclick: () => { if (sendNow) { done(); send(text); } else fill(text); } }, h('span', { text: label || text }), icon('arrow', 'ic--sm'));
  const opt = OPTIONS[it.id];
  let form = null;
  if (opt) {
    const values = {};
    const fields = opt.fields.map(([name, choices, placeholder]) => {
      if (choices) {
        values[name] = choices[0];
        const sel = h('select', { class: 'dopt__select', 'aria-label': `${it.title} ${name}` }, ...choices.map((c) => h('option', { value: c, text: c })));
        sel.addEventListener('change', () => { values[name] = sel.value; });
        return h('label', { class: 'dopt' }, h('span', { class: 'dopt__name mono', text: name }), sel);
      }
      values[name] = '';
      const inp = h('input', { class: 'dopt__input', type: 'text', placeholder, 'aria-label': `${it.title} ${name}` });
      inp.addEventListener('input', () => { values[name] = inp.value.trim(); });
      return h('label', { class: 'dopt dopt--wide' }, h('span', { class: 'dopt__name mono', text: name }), inp);
    });
    form = h('div', { class: 'detail__opts' }, ...fields,
      h('button', { class: 'btn btn--ink', type: 'button', onclick: () => fill(opt.ask(values)) }, 'Start', icon('arrow', 'ic--sm')));
  }
  return h('div', { class: 'detail', role: 'region', 'aria-label': it.title },
    h('div', { class: 'detail__head' },
      h('span', { class: 'detail__ic' }, icon(it.icon)),
      h('div', { class: 'detail__titles' },
        h('p', { class: 'kicker', text: g.group }),
        h('h2', { class: 'detail__title', text: it.title })),
      h('button', { class: 'iconbtn', type: 'button', 'aria-label': 'Close', onclick: () => done(true) }, icon('close'))),
    h('p', { class: 'detail__desc', text: it.desc }),
    it.who ? h('p', { class: 'detail__who mono', text: it.who }) : null,
    h('p', { class: 'detail__for' }, h('span', { class: 'mono', text: 'For' }),
      h('b', { text: (S.focus && S.engById.get(S.focus)?.title) || 'a new engagement' }),
      h('button', { class: 'linkbtn', type: 'button', onclick: () => openEngagementPicker() }, 'Change')),
    form,
    it.docs ? h('div', { class: 'detail__docs' }, ...DOCS.map(([id, label]) => h('button', { class: 'docchip', type: 'button',
      onclick: () => fill(docAsk(id, label)) }, label, h('span', { class: 'docchip__tag mono', text: `#${id}` })))) : null,
    it.docs ? null : h('div', { class: 'detail__asks' },
      h('p', { class: 'detail__label mono', text: opt ? 'Or start with' : 'Start with' }),
      ask(it.ask), it.also ? ask(it.also.ask, it.also.label, it.also.send) : null,
      it.attach ? h('button', { class: 'btn', type: 'button', onclick: () => { done(); $('#fileInput').click(); } }, icon('clip', 'ic--sm'), 'Add files') : null));
}

function paintTiles() {
  const box = $('#homeTiles');
  if (!box) return;
  const g = CAPS.find((x) => x.id === HOME.tab) || CAPS[1];
  document.querySelectorAll('.htab').forEach((b) => b.setAttribute('aria-selected', String(b.dataset.tab === g.id)));
  box.replaceChildren(
    h('div', { class: 'tiles2', role: 'tabpanel', 'aria-label': g.group }, g.items.map((it) => h('button', {
      class: 'ctile', type: 'button', 'aria-haspopup': 'dialog', title: it.short, onclick: () => openCapability(it, g) },
    icon(it.icon), h('span', { class: 'ctile__label', text: it.label || it.title })))));
}

function openAskPanel() {
  let current = 0;
  const sentence = h('p', { class: 'anatomy__sentence' });
  const tabs = h('div', { class: 'anatomy__tabs', role: 'tablist', 'aria-label': 'Example requests' });
  const paint = () => {
    sentence.replaceChildren(...ASK_EXAMPLES[current].parts.map((part, i) => h('span', { class: `anatomy__part anatomy__part--${i}` },
      h('span', { class: 'anatomy__words', text: part }), h('span', { class: 'anatomy__label mono', text: ASK_PARTS[i] }))));
    tabs.querySelectorAll('button').forEach((b, i) => b.setAttribute('aria-selected', String(i === current)));
  };
  ASK_EXAMPLES.forEach((ex, i) => tabs.append(h('button', { class: 'anatomy__tab', type: 'button', role: 'tab', onclick: () => { current = i; paint(); } }, ex.label)));
  paint();
  const tip = (title, text) => h('li', { class: 'tip' }, h('p', { class: 'tip__title', text: title }), h('p', { class: 'tip__text', text }));
  openSheet({ title: 'How to ask', size: 'work', sub: 'A good request names four things. Leave one out and IA Next asks, or uses the engagement in focus.', body: h('div', { class: 'panel' },
    h('figure', { class: 'anatomy' }, h('div', { class: 'anatomy__top' }, tabs,
      h('button', { class: 'btn btn--ink', type: 'button', onclick: () => { closeSheet(); fillComposer(ASK_EXAMPLES[current].parts.join(' ')); } }, 'Use this request', icon('arrow', 'ic--sm'))),
    sentence),
    h('ul', { class: 'tips' },
      tip('Hashtags pick the output', '#prd, #roadmap, #personas, #mindmap, #datatable, #audio, #themes. Make lists them all.'),
      tip('Focus an engagement', 'Its files and findings are used. New research runs only when you ask.'),
      tip('Name the data', 'A subreddit (r/NEU), a publication (Higher Ed Dive) or an industry.'))) });
}

function openDataPanel() {
  const go = (label, fn, packs) => h('button', { class: 'linkbtn', type: 'button', 'data-open-packs': packs ? '' : null,
    onclick: () => { closeSheet(); fn(); } }, label, icon('arrow', 'ic--sm'));
  const row = (ic, name, how, does, action) => h('tr', null,
    h('th', { scope: 'row' }, h('span', { class: 'srctab__name' }, icon(ic, 'ic--sm'), name)),
    h('td', null, how), h('td', null, does), h('td', { class: 'srctab__act' }, action || h('span', { class: 'srctab__auto', text: 'Automatic' })));
  openSheet({ title: 'Where the evidence comes from', size: 'work', sub: 'Research reads your files, the data packs you pick and the web. Reddit listening reads the subreddits you name.', body: h('div', { class: 'panel' },
    h('div', { class: 'srctab' }, h('div', { class: 'srctab__wrap' }, h('table', null,
      h('thead', null, h('tr', null, ...['Source', 'How you use it', 'What IA Next does', ''].map((x) => h('th', { scope: 'col', text: x })))),
      h('tbody', null,
        row('clip', 'Your files', 'Files, or drop them on the page', 'Reads and quotes each one', go('Add files', () => $('#fileInput').click())),
        row('packs', 'Data packs', ['Data packs, or Auto', h('span', { 'data-pack-stats': '', hidden: true }, ' (', h('span', { 'data-pack-stat': 'packs' }), ' packs, ',
          h('span', { 'data-pack-stat': 'sources' }), ' sources)')], 'Searches every source in each pack', go('Choose', openPacks, true)),
        row('social', 'Reddit', 'Name a subreddit: r/NEU', "Themes and sentiment from Social Research's engine", go('Try it', () => fillComposer(CAPS[0].items[1].ask))),
        row('book', 'Publications', 'Name one: "in Higher Ed Dive"', 'Searches it directly, keeps each date', go('Try it', () => fillComposer('Research [topic] in [publication name] and the web'))),
        row('globe', 'The web and news', 'Nothing to do', 'Searched on every report', null),
        row('layers', 'Earlier research', 'Nothing to do', 'Reused when it fits a new question', null)))))) });
  refreshPacks();                                   // fills the live pack counts
}

function renderHome() {
  $('#home').replaceChildren(
    h('header', { class: 'hello' },
      h('h1', { class: 'hello__title', text: 'What do you want to make?' }),
      h('p', { class: 'hello__sub' }, 'Ask in plain words, or pick a tile. ', h('span', { id: 'heroState', class: 'hero__state', text: 'Ready.' }))),
    h('div', { class: 'htabs', role: 'tablist', 'aria-label': 'What IA Next does' }, CAPS.map((g) => h('button', {
      class: 'htab', type: 'button', role: 'tab', 'data-tab': g.id, onclick: () => { HOME.tab = g.id; paintTiles(); } },
    h('span', { class: 'htab__n mono', text: g.step }), h('span', { class: 'htab__full', text: g.group }),
    h('span', { class: 'htab__short', text: g.group.split(' ')[0] })))),
    h('div', { id: 'homeTiles', class: 'hometiles' }),
    h('div', { class: 'hlinks' },
      h('button', { class: 'linkbtn', type: 'button', onclick: openAskPanel }, 'How to ask'),
      h('button', { class: 'linkbtn', type: 'button', onclick: openDataPanel }, 'Where the evidence comes from'),
      h('button', { class: 'linkbtn', type: 'button', onclick: openMake }, 'Everything in one list')),
    h('section', { id: 'recent', class: 'recent', 'aria-labelledby': 'recentTitle' }));
  paintTiles();
  S.bandSig = ''; S.recentSig = '';
  updateBand();
  updateRecent();
  updatePresence();
}

function homeVisible() { return !$('#home').hidden; }

function showView() {
  const empty = !S.items.length;
  $('#home').hidden = !empty;
  $('#thread').hidden = empty;
  if (empty && !$('#home').childElementCount) renderHome();
  updatePendingBar();
}

// ---- digest and approvals ------------------------------------------------------------------------
async function eventsSince(after, maxPages = 10) {
  const out = [];
  let cursor = after;
  for (let i = 0; i < maxPages; i++) {
    const r = await api(`/api/events?after=${cursor}`);
    const ev = r.events || [];
    out.push(...ev);
    if (ev.length < 200) break;
    cursor = ev[ev.length - 1].id;
  }
  return out;
}

async function loadDigestIds() {
  const d = S.digest;
  if (!d) return;
  const key = `${d.since_event}:${d.last_event}`;
  if (S.digestIds.key === key) return;
  try {
    const ev = await eventsSince(d.since_event);
    const fin = [], fail = [];
    for (const e of ev) {
      if (!e.task_id) continue;
      if (e.kind === 'task_done') { if (!fin.includes(e.task_id)) fin.push(e.task_id); }
      if (e.kind === 'task_failed') { if (!fail.includes(e.task_id)) fail.push(e.task_id); }
    }
    S.digestIds = { key, finished: fin.reverse(), failed: fail.reverse() };
  } catch { /* keep the counts from the digest */ }
}

function digestRows() {
  const d = S.digest;
  if (!d) return [];
  const rows = [];
  const fin = S.digestIds.finished.length || d.finished.length;
  const fail = S.digestIds.failed.length || d.failed.length;
  if (fin) rows.push({ dot: 'done', text: `${fin} finished`, go: fin === 1 ? 'Open' : 'See them',
    act: () => openTaskSet(S.digestIds.finished, 'Finished since you last looked') });
  if (fail) rows.push({ dot: 'failed', text: `${fail} did not finish`, go: fail === 1 ? 'Open' : 'See them',
    act: () => openTaskSet(S.digestIds.failed, 'Did not finish') });
  if (d.pending_approvals) rows.push({ dot: 'ask', text: `${plural(d.pending_approvals, 'approval')} waiting`, go: 'Review', act: () => openApprovals() });
  if (d.paused_schedules.length) rows.push({ dot: 'muted', text: `${plural(d.paused_schedules.length, 'schedule')} paused`, go: 'Review', act: () => openPanel('schedules') });
  if (d.new_memory_candidates) rows.push({ dot: 'muted', text: `${plural(d.new_memory_candidates, 'note')} to review`, go: 'Memory', act: () => openPanel('memory') });
  return rows.slice(0, 4);
}

// What happened since you last looked lives behind one sidebar item (owner, 2026-11-19: the counts on the home page
// were "useless clutter"): the item shows a count, and the list opens in a side panel only when asked for.
function updateBand() {
  const n = digestRows().length;
  const badge = $('#railUpdates');
  if (badge) { badge.textContent = n ? String(n) : ''; badge.hidden = !n; }
}

function paintUpdates(body) {
  const rows = digestRows();
  body.replaceChildren(rows.length
    ? h('div', { class: 'panel' },
      h('ul', { class: 'uplist' }, rows.map((r) => h('li', null, h('button', { class: 'uprow', type: 'button', onclick: () => { closeSheet(); r.act(); } },
        h('span', { class: `dot dot--${r.dot}`, 'aria-hidden': 'true' }), h('span', { class: 'uprow__text', text: r.text }), h('span', { class: 'uprow__go', text: r.go }))))),
      h('div', null, h('button', { class: 'btn', type: 'button', onclick: async () => { await markDigestRead(); paintUpdates(body); } }, icon('check', 'ic--sm'), 'Mark as read')))
    : h('div', { class: 'empty' }, h('p', { text: 'Nothing new since you last looked.' })));
}

async function markDigestRead() {
  try {
    await api('/api/digest/seen', { method: 'POST' });
    S.digest = await api('/api/digest');
    S.digestIds = { key: '', finished: [], failed: [] };
    S.bandSig = '';
    updateBand();
    toast('Marked as read.');
  } catch { toast('Could not mark it as read. Try again in a moment.'); }
}

function approvalCard(a) {
  const txt = P.approvalText(a, S.threshold);
  const actions = h('div', { class: 'approval__actions' });
  const card = h('div', { class: 'approval', 'data-approval': a.id },
    h('div', { class: 'approval__ic' }, icon('approve')),
    h('p', { class: 'approval__title', text: txt.title }),
    txt.what ? h('p', { class: 'approval__what', text: txt.what }) : null,
    txt.cost ? h('p', { class: 'approval__cost', text: txt.cost }) : null,
    actions);
  const decide = async (approve) => {
    actions.querySelectorAll('button').forEach((b) => { b.disabled = true; });
    try {
      const r = await api(`/api/approvals/${encodeURIComponent(a.id)}`, { method: 'POST', json: { approve } });
      const st = r.approval && r.approval.status;
      const started = r.started || {};
      let args = {};
      try { args = JSON.parse(a.args_json || '{}'); } catch { args = {}; }
      let msg = 'Declined. Nothing was done.';
      if (st === 'approved') {
        if (started.task_id) msg = 'Approved. The work has started.';
        else if (a.tool === 'generate_video') msg = 'Approved. The video is being made; it appears here when it is ready.';
        else if (a.tool === 'create_schedule') msg = `Approved. The schedule is set to run ${P.interval(args.every_minutes)}.`;
        else msg = 'Approved.';
      }
      actions.replaceWith(h('p', { class: 'approval__done', text: msg }));
      noteForAgent(`The person ${st === 'approved' ? 'approved' : 'declined'}: ${txt.title}${txt.what ? ` (${txt.what})` : ''}`);
      if (st === 'approved' && started.task_id) {
        card.after(card.closest('.thread') ? taskCard(started.task_id) : h('div', { class: 'approval__actions' },
          h('button', { class: 'btn btn--teal', type: 'button', onclick: () => openTask(started.task_id) }, 'Watch it run')));
      }
      if (st === 'approved' && a.tool === 'generate_video' && args.engagement_id) awaitNewVideo(args.engagement_id, card, a.id);
      S.approvals = S.approvals.filter((x) => x.id !== a.id);
      updatePendingBar();
      refreshAll();
    } catch (e) {
      actions.querySelectorAll('button').forEach((b) => { b.disabled = false; });
      toast(e.status === 404 ? 'That approval no longer exists.' : 'Could not record your decision. Try again.');
    }
  };
  actions.append(
    h('button', { class: 'btn btn--accent', type: 'button', onclick: () => decide(true) }, icon('check', 'ic--sm'), 'Approve'),
    h('button', { class: 'btn', type: 'button', onclick: () => decide(false) }, 'Decline'));
  return card;
}

async function awaitNewVideo(eid, anchor, aid) {
  const before = new Set(((S.media.get(eid) || {}).videos || []).map((v) => v.view));
  const t0 = Date.now();
  const line = anchor.querySelector('.approval__done');
  // the clip is followed to its end: it stopped looking after six minutes and never said a clip had failed (QA 25 Nov)
  while (Date.now() - t0 < 60 * 60 * 1000) {
    await new Promise((r) => setTimeout(r, 5000));
    if (!anchor.isConnected) return;
    if (aid) {
      try {
        const s = await api(`/api/approvals/${encodeURIComponent(aid)}/video`);
        if (s.state === 'failed') {
          if (line) line.textContent = `The video could not be made: ${s.error}`;
          return;
        }
        if (line && s.state === 'working') setText(line, `Approved. The video is being made on this machine (${P.duration(s.minutes * 60)} so far); it appears here when it is ready.`);
        if (line && s.state === 'interrupted') setText(line, 'Approved. The app restarted while the video was being made; it is being made again.');
        if (line && s.state === 'ready') setText(line, 'Approved. The video is ready.');
      } catch { /* keep waiting */ }
    }
    try {
      const m = await api(`/api/engagements/${encodeURIComponent(eid)}/media`);
      S.media.set(eid, m);
      const fresh = (m.videos || []).find((v) => !before.has(v.view));
      if (fresh && isView(fresh.view)) {
        addMediaItem('video', fresh.view, 'The video you approved is ready');
        S.recentSig = '';
        updateRecent();
        return;
      }
    } catch { /* keep waiting */ }
  }
}

function updatePendingBar() {
  const chip = $('#pendingBar');
  const n = S.approvals.length;
  if (!n) { chip.hidden = true; return; }
  chip.hidden = false;
  chip.setAttribute('aria-label', `${plural(n, 'approval')} waiting for you. Review`);
  chip.replaceChildren(icon('approve', 'ic--sm'), h('span', { class: 'apprchip__text', text: `${plural(n, 'approval')} waiting` }));
}

// ---- recent work ---------------------------------------------------------------------------------
function rowAsTask(row) {
  return { ...row, brief: {}, nodes: [] };
}

function workItems() {
  const items = S.tasks.map((t) => ({ type: 'task', key: t.id, ts: t.created, status: t.status }));
  for (const [eid, m] of S.media) {
    for (const im of (m.images || []).filter((x) => isView(x.view))) items.push({ type: 'media', kind: 'image', key: im.view, view: im.view, ts: im.modified, eid, status: 'done' });
    for (const v of (m.videos || []).filter((x) => isView(x.view))) items.push({ type: 'media', kind: 'video', key: v.view, view: v.view, ts: v.modified, eid, status: 'done' });
  }
  return items.sort((a, b) => b.ts - a.ts);
}

function updateRecent() {
  const sec = $('#recent');
  if (!sec) return;
  const items = workItems().slice(0, 4);
  const sig = items.map((i) => `${i.key}:${i.status}`).join('|');
  if (sig === S.recentSig) return;
  S.recentSig = sig;
  sec.hidden = !items.length;
  if (!items.length) { sec.replaceChildren(); return; }
  sec.replaceChildren(
    h('div', { class: 'recent__head' },
      h('h2', { class: 'recent__title mono', id: 'recentTitle', text: 'Recent work' }),
      h('button', { class: 'linkbtn', type: 'button', onclick: () => openPanel('work') }, 'See all')),
    h('div', { class: 'workgrid' }, items.map(workCard)));
}

const thumbObserver = new ResizeObserver((entries) => {
  for (const e of entries) {
    const f = e.target.querySelector('.thumb__frame');
    if (!f) continue;
    const k = e.contentRect.width / 1200;
    f.style.transform = `scale(${k.toFixed(4)})`;
  }
});

function thumbFor(t) {
  const box = h('div', { class: 'card__thumb', 'aria-hidden': 'true' });
  const k = P.kindOfTask(t);
  box.append(h('span', { class: 'card__type' }, icon(k.icon), k.label));
  if (t.status === 'failed') { box.append(h('div', { class: 'thumb__glyph thumb__glyph--failed' }, icon(k.icon))); return box; }
  if (t.status !== 'done') { box.append(h('div', { class: 'thumb__glyph thumb__glyph--working' }, presenceEl({ state: 'working' }))); return box; }
  const view = `/api/tasks/${encodeURIComponent(t.id)}/view`;
  if (t.kind === 'diagram') {
    // the picture itself, never a page: a diagram shows in the conversation as drawn (plan Part 6, S8 and S4)
    box.append(h('img', { class: 'thumb__img thumb__img--contain', src: taskFile(t, pictureName(t)), alt: '', loading: 'lazy' }));
  } else if (['journey_map', 'deck', 'social', 'themes', 'datatable', 'audio_overview', 'video_transcript', 'career_doc'].includes(t.kind)) {
    box.append(h('iframe', { class: 'thumb__frame', src: view, sandbox: '', loading: 'lazy', tabindex: '-1', title: `${k.label} preview`, referrerpolicy: 'no-referrer' }));
    thumbObserver.observe(box);
  } else if (t.kind === 'artifact') {
    // The wrapper page sandboxes HiC's document itself, as it does a prototype.
    box.append(h('iframe', { class: 'thumb__frame', src: view, loading: 'lazy', tabindex: '-1', title: 'Document preview', referrerpolicy: 'no-referrer' }));
    thumbObserver.observe(box);
  } else if (t.kind === 'prototype') {
    // The wrapper page sandboxes the prototype itself (see the note at the top of this file).
    box.append(h('iframe', { class: 'thumb__frame', src: `${view}?embed=1`, loading: 'lazy', tabindex: '-1', title: 'Prototype preview', referrerpolicy: 'no-referrer' }));
    thumbObserver.observe(box);
  } else if (t.kind === 'research_report') {
    const title = h('h4', { text: P.taskTitle(t, S.engById.get(t.engagement_id)) });
    const para = h('p');
    box.append(h('div', { class: 'thumb__page' }, title, para));
    getReport(t.id).then((md) => {
      const lines = md.split('\n').map((l) => l.trim());
      const h1 = lines.find((l) => /^#\s/.test(l));
      const p = lines.find((l) => l && !/^(#|-|\*|\||\d+\.|>)/.test(l));
      if (h1) title.textContent = h1.replace(/^#\s*/, '');
      if (p) para.textContent = p.replace(/\*\*/g, '').replace(/\s*\[S\d+\]/g, '');
    }).catch(() => {});
  } else if (t.kind === 'transcript') {
    const q = h('q');
    const who = h('span');
    box.append(h('div', { class: 'thumb__quote' }, q, who));
    getFindings(t.id).then((d) => {
      const f = (d.findings || [])[0];
      if (f) { q.textContent = f.quote || f.claim || ''; who.textContent = f.speaker ? f.speaker : ''; }
    }).catch(() => {});
  } else {
    box.append(h('div', { class: 'thumb__glyph' }, icon(k.icon)));
  }
  return box;
}

// Managing outputs (owner, 28 Nov: "I need a way to manage outputs, like renaming, deleting, etc."). Each card has a small
// menu: Rename (the person's own name, shown everywhere) and Delete (kept in Recently deleted, with Undo on the card).
document.addEventListener('click', (ev) => {          // one listener closes any open output menu on a click elsewhere
  for (const m of document.querySelectorAll('.omenu:not([hidden])')) if (!m.parentElement.contains(ev.target)) m.hidden = true;
});
function setTaskTitle(tid, title) {
  const row = S.tasks.find((x) => x.id === tid);
  if (row) row.title = title;
  if (S.full.has(tid)) S.full.get(tid).title = title;
}
function outputMenu(tid, card, t) {
  const running = ['queued', 'running', 'stopping'].includes(t.status);
  const menu = h('div', { class: 'omenu', role: 'menu', hidden: true });
  const btn = h('button', { class: 'btn btn--quiet omenu__btn', type: 'button', 'aria-haspopup': 'menu', 'aria-label': 'More actions', title: 'Rename or delete',
    onclick: (ev) => { ev.stopPropagation(); menu.hidden = !menu.hidden; } }, '⋯');
  const close = () => { menu.hidden = true; };
  const rename = () => {
    close();
    const title = card.querySelector('.card__title');
    if (!title) return;
    const was = title.textContent;
    const input = h('input', { class: 'cv__in card__rename', 'aria-label': 'New name', maxlength: '120' });
    input.value = was;
    let done = false;
    const finish = async (save) => {
      if (done) return;
      done = true;
      const name = input.value.trim();
      const back = h('h3', { class: 'card__title', text: save && name ? name : was });
      input.replaceWith(back);
      if (!save || name === was) return;
      try {
        const r = await api(`/api/tasks/${encodeURIComponent(tid)}`, { method: 'PATCH', json: { title: name } });
        setTaskTitle(tid, r.title);
        if (!r.title) back.textContent = P.taskTitle({ ...(S.full.get(tid) || S.tasks.find((x) => x.id === tid) || {}), title: '' }, S.engById.get(t.engagement_id));
        S.recentSig = null;
        if (homeVisible()) updateRecent();
      } catch (e) { back.textContent = was; toast(`Could not rename: ${e.message || e}`); }
    };
    input.addEventListener('keydown', (ev) => { if (ev.key === 'Enter') finish(true); if (ev.key === 'Escape') finish(false); });
    input.addEventListener('blur', () => finish(true));
    title.replaceWith(input);
    input.focus();
    input.select();
  };
  const del = async () => {
    close();
    try {
      await api(`/api/tasks/${encodeURIComponent(tid)}`, { method: 'DELETE' });
    } catch (e) { toast(`Could not delete: ${e.message || e}`); return; }
    S.tasks = S.tasks.filter((x) => x.id !== tid);
    S.recentSig = null;
    card.classList.add('card--deleted');
    card.replaceChildren(h('p', { class: 'card__detail', text: 'Deleted. It stays in Recently deleted until you delete it for good.' }),
      h('button', { class: 'btn btn--quiet', type: 'button', text: 'Undo', onclick: async () => {
        try {
          await api(`/api/tasks/${encodeURIComponent(tid)}/restore`, { method: 'POST' });
          const r = await api('/api/tasks');
          S.tasks = r.tasks || [];
          card.replaceWith(workCard({ type: 'task', key: tid }));
          S.recentSig = null;
          if (homeVisible()) updateRecent();
        } catch (e) { toast(`Could not restore: ${e.message || e}`); }
      } }));
  };
  menu.append(h('button', { class: 'omenu__item', type: 'button', role: 'menuitem', text: 'Rename', onclick: rename }),
    h('button', { class: 'omenu__item omenu__item--warn', type: 'button', role: 'menuitem', text: running ? 'Delete (stop it first)' : 'Delete',
      disabled: running || null, onclick: del }));
  return h('div', { class: 'omenu__wrap' }, btn, menu);
}
function recentlyDeletedEl(eid) {
  const box = h('div', { class: 'proc' });
  const d = h('details', { class: 'task__time deleted' }, h('summary', { text: 'Recently deleted' }), box);
  const load = async () => {
    try {
      const r = await api(`/api/tasks?deleted=true${eid ? `&engagement_id=${encodeURIComponent(eid)}` : ''}`);
      const rows = r.tasks || [];
      if (!rows.length) { box.replaceChildren(h('p', { class: 'task__tnone', text: 'Nothing deleted.' })); return; }
      box.replaceChildren(h('ul', { class: 'deleted__list' }, rows.map((t) => {
        const forever = h('button', { class: 'btn btn--quiet omenu__item--warn', type: 'button', text: 'Delete for good' });
        forever.addEventListener('click', async () => {
          if (!forever.dataset.sure) { forever.dataset.sure = '1'; forever.textContent = 'Click again: its files are removed'; return; }
          try { await api(`/api/tasks/${encodeURIComponent(t.id)}?forever=true`, { method: 'DELETE' }); load(); } catch (e) { toast(`Could not delete: ${e.message || e}`); }
        });
        return h('li', { class: 'deleted__row' },
          h('span', { class: 'deleted__name', text: `${P.taskTitle(rowAsTask(t), S.engById.get(t.engagement_id))} · ${P.kindOfTask(t).label} · deleted ${P.ago(t.deleted)}` }),
          h('button', { class: 'btn btn--quiet', type: 'button', text: 'Restore', onclick: async () => {
            try {
              await api(`/api/tasks/${encodeURIComponent(t.id)}/restore`, { method: 'POST' });
              const all = await api('/api/tasks');
              S.tasks = all.tasks || [];
              S.recentSig = null;
              if (homeVisible()) updateRecent();
              load();
              toast('Restored: it is back in Work.');
            } catch (e) { toast(`Could not restore: ${e.message || e}`); }
          } }), forever);
      })));
    } catch { box.replaceChildren(h('p', { class: 'task__tnone', text: 'Could not load Recently deleted.' })); }
  };
  d.addEventListener('toggle', () => { if (d.open) load(); });
  return d;
}

function workCard(item) {
  if (item.type === 'media') return mediaCard(item);
  const tid = item.key;
  const row = S.tasks.find((x) => x.id === tid);
  const card = h('article', { class: 'card', 'data-task': tid });
  let shown = null;
  const paint = (t) => {
    const k = P.kindOfTask(t);
    const eng = S.engById.get(t.engagement_id);
    const title = P.taskTitle(t, eng);
    const st = P.taskState(t.status);
    const detail = P.taskDetail(t);
    if (shown && shown.status === t.status) {
      const d = card.querySelector('.card__detail');
      if (d && detail) d.textContent = detail;
      // (28 Nov) a card painted from the short list row says "Report"; its full task names it ("Deep research on ...")
      const ti = card.querySelector('h3.card__title');
      if (ti && title && ti.textContent !== title) ti.textContent = title;
      return;
    }
    shown = { status: t.status };
    const thumb = thumbFor(t);
    thumb.addEventListener('click', () => openTask(tid));
    card.replaceChildren(thumb,
      h('h3', { class: 'card__title', text: title }),
      h('p', { class: 'card__detail', text: detail }),
      h('div', { class: 'card__foot' },
        h('span', { class: `pill pill--${st.key}`, text: t.status === 'done' ? `${st.word}, ${P.ago(t.updated || t.created)}` : st.word }),
        h('div', { class: 'card__acts' }, outputMenu(tid, card, t),
          h('button', { class: 'btn card__open', type: 'button', 'aria-label': `Open ${k.label.toLowerCase()}: ${title}`, onclick: () => openTask(tid) }, 'Open'))));
  };
  if (S.full.has(tid)) paint(S.full.get(tid));
  else if (row) paint(rowAsTask(row));
  else card.append(h('p', { class: 'card__detail', text: 'Loading.' }));
  watch(tid, card, paint);
  return card;
}

function mediaCard(item) {
  const eng = S.engById.get(item.eid);
  const label = item.kind === 'video' ? 'Video' : 'Image';
  const thumb = h('div', { class: `card__thumb${item.kind === 'video' ? ' card__thumb--video' : ''}`, 'aria-hidden': 'true', onclick: () => openMedia(item) },
    h('span', { class: 'card__type' }, icon(item.kind), label),
    item.kind === 'video'
      ? [h('video', { class: 'thumb__img', src: `${item.view}#t=0.5`, muted: true, preload: 'metadata', playsinline: true, tabindex: '-1' }),
        h('div', { class: 'thumb__play' }, h('span', null, icon('play')))]
      : h('img', { class: 'thumb__img', src: item.view, alt: '', loading: 'lazy' }));
  return h('article', { class: 'card' }, thumb,
    h('h3', { class: 'card__title', text: eng ? eng.title : label }),
    h('p', { class: 'card__detail', text: `${label} made by the Media Producer` }),
    h('div', { class: 'card__foot' },
      h('span', { class: 'pill pill--done', text: `Ready, ${P.ago(item.ts)}` }),
      h('button', { class: 'btn card__open', type: 'button', 'aria-label': `Open ${label.toLowerCase()}`, onclick: () => openMedia(item) }, 'Open')));
}

function getReport(tid) {
  if (!S.reports.has(tid)) S.reports.set(tid, api(`/api/tasks/${encodeURIComponent(tid)}/report`).then((x) => String(x)));
  return S.reports.get(tid);
}

function getFindings(tid) {
  return getReport(tid).then((txt) => { try { return JSON.parse(txt); } catch { return { findings: [] }; } });
}

// ---- task card -----------------------------------------------------------------------------------
// Harness WS-H18 (26 Nov): where a finished task's time went, each step's lines with their seconds, loaded on open. A
// deep research run took 58 minutes and nothing on the card said where 24 of them went.
function timeEl(t) {
  const box = h('div', { class: 'task__timeline' });
  const d = h('details', { class: 'task__time' }, h('summary', { text: 'Where the time went' }), box);
  d.addEventListener('toggle', async () => {
    if (!d.open || box.dataset.loaded) return;
    box.dataset.loaded = '1';
    try {
      const r = await api(`/api/tasks/${encodeURIComponent(t.id)}/timeline`);
      // consecutive progress lines of one activity ("reading every source of the chosen packs: 20 of 179 asked") are one row
      const lines = [];
      for (const x of r.lines || []) {
        const key = `${x.specialist}|${String(x.doing).split(':')[0]}`;
        const last = lines[lines.length - 1];
        if (last && last.key === key && String(x.doing).includes(':')) { last.seconds += x.seconds; last.doing = String(x.doing).split(':')[0]; last.parts += 1; }
        else lines.push({ ...x, key, parts: 1 });
      }
      if (!lines.length) { box.replaceChildren(h('p', { class: 'task__tnone', text: 'No timings were recorded for this work.' })); return; }
      const most = Math.max(...lines.map((x) => x.seconds));
      box.replaceChildren(h('ol', null, lines.map((x, i) => h('li', { style: `--i:${i}` },
        h('span', { class: 'task__tstep', text: x.specialist }),
        h('span', { class: 'task__tdoing', text: x.doing, title: x.doing }),
        h('span', { class: 'task__tbar', 'aria-hidden': 'true' }, h('i', { style: `width:${Math.max(2, Math.round(100 * x.seconds / most))}%` })),
        h('span', { class: 'task__tsec mono', text: P.duration(x.seconds) })))));
    } catch {
      delete box.dataset.loaded;
      box.replaceChildren(h('p', { class: 'task__tnone', text: 'Could not load the timings.' }));
    }
  });
  return d;
}

// 28 Nov (owner): "full transparency with each deep research stage and model handling each tool call and skill ... in
// the ui". How a piece of work was made, from the run's own records: stages and models, every model call in the step it
// ran in, web queries, data packs and how each was read, Reddit, YouTube, Library picks, period, skills, the card's
// choices. Closed until opened; while open it refreshes with the card, from a cache so it never blanks.
const PROCESS = new Map();
const fmtN = (n) => Number(n || 0).toLocaleString('en-US');
function callChip(c) {
  const bits = [modelName(c.model), `${fmtN(c.input_tokens)} in`, `${fmtN(c.output_tokens)} out`,
    c.seconds ? P.duration(c.seconds) : '', c.load_seconds > 1 ? `load ${P.duration(c.load_seconds)}` : ''].filter(Boolean);
  return h('span', { class: 'proc__call mono', title: 'A model call made in this step', text: bits.join(' · ') });
}
const KIND_PLURAL = { 'data pack source': 'data pack sources', 'YouTube video (transcribed)': 'YouTube videos (transcribed)',
  'Reddit post': 'Reddit posts', 'web or news page': 'web or news pages', 'your file': 'your files',
  'Library page you ticked': 'Library pages you ticked' };                // process._kind's labels
const modelName = (m) => (m === 'rules' ? 'rules in code, no model' : String(m || '').replace(/^hf\.co\/[^/]+\//, ''));
function procParts(a) {
  const out = [h('p', { class: 'proc__head', text: `${(a.models || []).map(modelName).join(', ') || 'no model'} · ${fmtN(a.calls)} model call${a.calls === 1 ? "" : "s"} · `
    + `${fmtN(a.tokens_in)} tokens in, ${fmtN(a.tokens_out)} out` })];
  out.push(h('h4', { class: 'proc__h', text: 'Stages' }), h('ol', { class: 'proc__stages' }, (a.stages || []).map((s) => h('li', { class: 'proc__stage', 'data-state': s.state || '' },
    h('p', { class: 'proc__sname' }, h('strong', { text: s.specialist }), h('span', { class: 'proc__model mono', text: ` ${modelName(s.model)}` }),
      s.seconds != null ? h('span', { class: 'proc__sec mono', text: ` · ${P.duration(s.seconds)}` }) : null),
    s.summary ? h('p', { class: 'proc__sum', text: s.summary }) : null,
    (s.steps || []).length ? h('ul', { class: 'proc__steps' }, s.steps.map((x) => h('li', null,
      h('span', { class: 'proc__doing', text: x.doing }), h('span', { class: 'proc__sec mono', text: ` ${P.duration(x.seconds)}` }),
      (x.calls || []).length ? h('div', { class: 'proc__calls' }, x.calls.map(callChip)) : null))) : null))));
  if ((a.unplaced_calls || []).length) out.push(h('div', { class: 'proc__calls' }, a.unplaced_calls.map(callChip)));
  const r = a.research;
  if (r) {
    out.push(h('h4', { class: 'proc__h', text: 'Sources' }));
    const kinds = Object.entries(r.sources_by_kind || {});
    out.push(h('p', { class: 'proc__line', text: `${r.sources} sources kept: ` + kinds.map(([k, n]) => plural(n, k, KIND_PLURAL[k] || k)).join(', ') }));
    if (r.window) out.push(h('p', { class: 'proc__line', text: `Period: ${r.window.label || ''} (${r.window.since || ''} to ${r.window.until || ''}). ${String(r.window.why || '').replace(/^./, (c) => c.toUpperCase())}` }));
    if ((r.queries || []).length) out.push(h('p', { class: 'proc__k', text: 'Web searches' }), h('ul', { class: 'proc__list' }, r.queries.map((q) => h('li', { class: 'mono', text: q }))));
    const pk = r.packs || {};
    if ((pk.chosen || []).length) {
      const cov = (pk.coverage || {}).other_kinds || {};
      const routes = Object.entries(cov.by_route || {}).map(([k, n]) => `${n} ${({ multi: 'through HiC search', crawl: 'sites crawled', channel: 'YouTube channels', site: 'site searches', reddit: 'Reddit feeds' })[k] || k}`);
      out.push(h('p', { class: 'proc__k', text: 'Data packs' }),
        h('p', { class: 'proc__line', text: `${pk.chosen.map((p) => (pk.names || {})[p] || p).join(', ')} (chosen by ${pk.chosen_by || 'the request'})${pk.query ? `, searched for "${pk.query}"` : ''}` }),
        routes.length ? h('p', { class: 'proc__line', text: `Sources reached: ${routes.join(', ')}; ${fmtN(cov.kept)} items kept from them` }) : null);
    }
    if (r.reddit) out.push(h('p', { class: 'proc__k', text: 'Reddit' }), h('p', { class: 'proc__line', text: `${r.reddit.kept || 0} posts kept`
      + Object.entries(r.reddit.by_pack || {}).map(([k, n]) => `; ${n} from ${((r.packs || {}).names || {})[k] || k}`).join('') }));
    if (r.youtube) {
      const pick = ((r.youtube.searches || {}).picked) || null;
      out.push(h('p', { class: 'proc__k', text: 'YouTube' }), h('p', { class: 'proc__line', text: pick
        ? `${pick.kept} of the ${pick.asked} videos you picked were transcribed` + ((pick.failed || []).length ? `; not readable: ${pick.failed.map((f) => f.id).join(', ')}` : '')
        : `${r.youtube.kept || 0} videos read as transcripts by the automatic search` }));
    }
    if ((r.publishers || []).length) out.push(h('details', { class: 'proc__more' }, h('summary', { text: `${r.publishers.length} publishers` }),
      h('p', { class: 'proc__line', text: r.publishers.join(' · ') })));
  }
  out.push(h('h4', { class: 'proc__h', text: 'Skills' }), (a.skills || []).length
    ? h('ul', { class: 'proc__list' }, a.skills.map((s) => h('li', { text: `${s.skill} v${s.version} (${s.kind}, chosen by ${s.chosen_by})` })))
    : h('p', { class: 'proc__line', text: 'No governed skill in this work: each stage used its built-in instructions.' }));
  if ((a.notes || []).length) out.push(h('h4', { class: 'proc__h', text: 'Decisions recorded' }), h('ul', { class: 'proc__list' },
    a.notes.map((n) => h('li', { text: `${n.what}: ${Object.entries(n.detail || {}).map(([k, v]) => `${k.replace(/_/g, ' ')} ${Array.isArray(v) ? v.join('; ') : typeof v === 'object' ? JSON.stringify(v) : v}`).join(', ')}` }))));
  const ch = Object.entries(a.choices || {});
  if (ch.length) out.push(h('h4', { class: 'proc__h', text: 'Your choices' }), h('dl', { class: 'proc__dl' },
    ch.flatMap(([k, v]) => [h('dt', { text: k.replace(/_/g, ' ') }), h('dd', { text: Array.isArray(v) ? v.join(', ') : String(v) })])));
  return out;
}
function processEl(t, extras = []) {
  const box = h('div', { class: 'proc' });
  // (28 Nov, owner: elegant and minimal) the timeline and the raw details sit inside this one panel, not as more rows
  const d = h('details', { class: 'task__time task__proc' }, h('summary', { text: 'How this was made' }), box,
    extras.length ? h('div', { class: 'proc__extras' }, extras) : null);
  const render = (a) => box.replaceChildren(...procParts(a).filter(Boolean));
  if (PROCESS.has(t.id)) render(PROCESS.get(t.id)); else box.append(h('p', { class: 'task__tnone', text: 'Loading.' }));
  d.addEventListener('toggle', async () => {
    if (!d.open) return;
    try {
      const a = await api(`/api/tasks/${encodeURIComponent(t.id)}/process`);
      PROCESS.set(t.id, a);
      render(a);
    } catch { if (!PROCESS.has(t.id)) box.replaceChildren(h('p', { class: 'task__tnone', text: 'Could not load how this was made.' })); }
  });
  return d;
}

// The memory a reply used (29 Nov, memory plan approach 8): each line with "Not here" (stop using it in this
// engagement, or for this kind of work) and "Wrong" (forget it). The person's word decides; it feeds the memory's usefulness.
function memoryReceipt(d) {
  const where = d.focus ? { scope_kind: 'engagement', scope: d.focus } : d.kind ? { scope_kind: 'kind', scope: d.kind } : null;
  return h('li', { class: 'receipt' }, h('span', { text: 'Memory used:' }), h('ul', { class: 'receipt__list' }, (d.ids || []).map((id, i) => {
    const acts = h('span', { class: 'receipt__acts' });
    const done = (t) => acts.replaceChildren(h('span', { class: 'receipt__done', text: t }));
    if (where) acts.append(h('button', { class: 'receipt__b', type: 'button', text: 'Not here', onclick: async () => {
      try { await api(`/api/beliefs/${encodeURIComponent(id)}/not_here`, { method: 'POST', json: where }); done(d.focus ? 'Not used in this engagement again' : 'Not used for this kind of work again'); }
      catch { toast('That could not be saved. Try again.'); }
    } }));
    acts.append(h('button', { class: 'receipt__b', type: 'button', text: 'Wrong', onclick: async () => {
      try { await api(`/api/beliefs/${encodeURIComponent(id)}/wrong`, { method: 'POST' }); done('Forgotten'); }
      catch { toast('That could not be saved. Try again.'); }
    } }));
    return h('li', null, h('span', { text: `${(d.claims || [])[i] || ''} (${(d.scopes || [])[i] || 'everything'}) ` }), acts);
  })));
}

// How a chat answer was made (28 Nov): the turn's own trace, loaded when opened: how it was routed, each tool call with
// what went in and what came back, every model call, skills and routing examples, and the work it started. The turn's
// own step view (the live steps, kept still) sits at the top of the same panel: one place, not two.
function turnProcessEl(trace, steps = null, extras = []) {
  const box = h('div', { class: 'proc' });
  const d = h('details', { class: 'turnsteps' }, h('summary', { text: 'How this answer was made' }), steps, box,
    extras.length ? h('div', { class: 'proc__extras' }, extras) : null);
  d.addEventListener('toggle', async () => {
    if (!d.open || box.dataset.loaded) return;
    box.dataset.loaded = '1';
    try {
      const tr = await api(`/api/traces/${encodeURIComponent(trace)}`);
      const parts = [];
      const calls = tr.model_calls || [];
      parts.push(h('p', { class: 'proc__head', text: `${[...new Set(calls.map((c) => c.model))].join(', ') || 'no model call (answered by code)'} · `
        + `${calls.length} model call${calls.length === 1 ? "" : "s"} · ${fmtN(calls.reduce((n, c) => n + (c.input_tokens || 0), 0))} tokens in` }));
      const note = { routed_in_code: 'Routed in code', routing_examples: 'Routing examples shown to the model', skill_used: 'Skill used',
        web_answer: 'Web search', copy_edited: 'Copy edited', plan_proposed: 'Plan card made', agent_tool: 'Tool', agent_step: 'Model step',
        turn_plan: 'Plan for this turn', web_answer_filed: 'Kept in the Library', beliefs_used: 'Memory used',
        memory_refreshed: 'Memory refreshed', belief_offered: 'Offered to remember', belief_added: 'Kept in memory' };
      const evs = (tr.events || []).filter((e) => note[e.kind] && !(e.kind === 'agent_tool' && e.data.state === 'start'));
      if (evs.length) parts.push(h('h4', { class: 'proc__h', text: 'What happened, in order' }), h('ol', { class: 'proc__list' }, evs.map((e) => {
        const d2 = e.data || {};
        if (e.kind === 'beliefs_used') return memoryReceipt(d2);
        const txt = e.kind === 'agent_tool' ? `${d2.tool}${d2.ok === false ? ' (failed)' : ''}`
          : e.kind === 'agent_step' ? `step ${d2.step} on ${d2.model || 'code'}`
          : e.kind === 'routed_in_code' ? `${[].concat(d2.tool).join(', ')}: ${d2.why || ''}`
          : e.kind === 'skill_used' ? `${d2.skill} v${d2.version}`
          : e.kind === 'routing_examples' ? `${(d2.ids || d2.examples || []).length || d2.count || ''} examples`
          : e.kind === 'web_answer' ? `${d2.found || 0} results read, ${d2.kept || 0} kept, ${d2.seconds || ''} s`
            + (d2.sources ? ` (${Object.entries(d2.sources).map(([k, n]) => `${n} ${k}`).join(', ')})` : '')
          : e.kind === 'web_answer_filed' ? `${d2.filed} pages filed (${d2.read_in_full} read in full)${d2.already ? `, ${d2.already} already there` : ''}, with a note in the engagement's memory`
          : e.kind === 'plan_proposed' ? `${d2.label || d2.tool}`
          : e.kind === 'turn_plan' ? (d2.steps || []).map((x) => (typeof x === 'string' ? x : x.step || x.text || '')).join('; ')
          : e.kind === 'copy_edited' ? `${d2.words_before} words to ${d2.words_after}${d2.reverted ? `, ${d2.reverted} changes put back` : ''}`
          : e.kind === 'beliefs_used' ? (d2.claims || []).map((c, i) => `${c} (${(d2.scopes || [])[i] || 'everything'})`).join('; ')
          : e.kind === 'memory_refreshed' ? 'your memory changed, so the model read it again'
          : e.kind === 'belief_offered' ? `${d2.claim || ''}`
          : e.kind === 'belief_added' ? `${d2.told ? 'you told me' : 'noticed, waiting for your yes'}, for ${d2.scope === 'always' ? 'everything' : d2.scope}`
          : JSON.stringify(d2).slice(0, 140);
        return h('li', { text: `${note[e.kind]}: ${txt}` });
      })));
      const steps = ((tr.transcript || {}).steps) || [];
      if (steps.length) parts.push(h('h4', { class: 'proc__h', text: 'Tool calls' }), h('ol', { class: 'proc__list' }, steps.map((s) => h('li', null,
        h('strong', { text: s.tool }), h('pre', { class: 'proc__pre', text: `in: ${JSON.stringify(s.input || {}).slice(0, 600)}\nout: ${(() => { const o = s.output ?? s.result ?? ''; return typeof o === 'string' ? o : JSON.stringify(o); })().slice(0, 600)}` })))));
      if (calls.length) parts.push(h('h4', { class: 'proc__h', text: 'Model calls' }), h('div', { class: 'proc__calls' }, calls.map(callChip)));
      if ((tr.tasks || []).length) parts.push(h('p', { class: 'proc__line', text: `Work started: ${tr.tasks.map((x) => `${x.kind} (${x.status})`).join(', ')}` }));
      box.replaceChildren(...parts);
    } catch {
      delete box.dataset.loaded;
      box.replaceChildren(h('p', { class: 'task__tnone', text: 'Could not load how this answer was made.' }));
    }
  });
  return d;
}

// A finished resume, cover letter or portfolio (owner, 28 Nov: "upload a resume, get advice on its writing and layout, have
// the system make recommended changes for me, have me able to approve them, and then output a word doc and pdf version
// of the approved resume, in addition to the form editor options"). Three disclosures, closed until opened.
const CV_LABEL = { name: 'Name', label: 'Title', email: 'Email', phone: 'Phone', location: 'Location', url: 'Website', summary: 'Summary',
  competencies: 'Core competencies', work: 'Roles', position: 'Title', company: 'Company', start: 'Start', end: 'End',
  highlights: 'Bullets, one per line', education: 'Education', institution: 'School', area: 'Field', studyType: 'Degree',
  skills: 'Skills', keywords: 'Skills, separated by commas', projects: 'Projects', description: 'Description', basics: 'Contact and summary',
  greeting: 'Greeting', paragraphs: 'Paragraphs, a blank line between them', closing: 'Closing', headline: 'Headline', intro: 'Introduction',
  about: 'About', cases: 'Case studies', title: 'Title', problem: 'Problem', approach: 'Approach', outcome: 'Outcome' };
const CV_LONG = new Set(['summary', 'description', 'intro', 'about', 'problem', 'approach', 'outcome']);
function cvField(key, val, kind) {
  // { el, read, shape }: shape "short" sits in the two-column grid, "long" spans it, "section" is a group of its own
  if (key === 'ref' || key === 'kind') return { el: null, read: () => val, shape: 'none' };
  const comma = key === 'keywords' || (key === 'skills' && kind === 'portfolio');
  if (Array.isArray(val) && (!val.length || typeof val[0] === 'string')) {
    const el = h(comma ? 'input' : 'textarea', { class: 'cv__in', rows: key === 'paragraphs' ? 10 : Math.min(8, Math.max(2, val.length + 1)) });
    el.value = val.join(comma ? ', ' : key === 'paragraphs' ? '\n\n' : '\n');
    return { el, shape: 'long', read: () => (comma ? el.value.split(',') : key === 'paragraphs' ? el.value.split(/\n\s*\n/) : el.value.split('\n'))
      .map((x) => x.trim()).filter(Boolean) };
  }
  if (Array.isArray(val)) {
    const items = val.map((v) => cvGroup(v, v.position ? [v.position, v.company].filter(Boolean).join(', ') : v.institution || v.name || v.title || '', kind));
    return { el: h('div', { class: 'cv__list' }, items.map((i) => i.el)), read: () => items.map((i) => i.read()), shape: 'section', heading: true };
  }
  if (val && typeof val === 'object') return { ...cvGroup(val, CV_LABEL[key] || key, kind), shape: 'section' };
  const long = CV_LONG.has(key);
  const el = h(long ? 'textarea' : 'input', { class: 'cv__in', rows: long ? 4 : null });
  el.value = val == null ? '' : String(val);
  return { el, read: () => el.value.trim(), shape: long ? 'long' : 'short' };
}
function cvGroup(obj, legend, kind, top = false) {
  // (28 Nov, owner: elegant) labels above their fields, short fields two to a row, one heading per section, no outer frame
  const parts = Object.entries(obj).map(([k, v]) => [k, cvField(k, v, kind)]);
  const cells = parts.filter(([, f]) => f.el).map(([k, f]) => {
    if (f.shape === 'section') {
      return h('div', { class: 'cv__section' }, f.heading ? h('h4', { class: 'cv__sechead', text: CV_LABEL[k] || k }) : null, f.el);
    }
    return h('label', { class: `cv__field cv__field--${f.shape}` }, h('span', { class: 'cv__fk', text: CV_LABEL[k] || k }), f.el);
  });
  const el = top ? h('div', { class: 'cv__top' }, cells)
    : h('fieldset', { class: 'cv__group' }, legend ? h('legend', { text: legend }) : null, cells);
  return { el, read: () => Object.fromEntries(parts.map(([k, f]) => [k, f.read()])) };
}
function cvRefreshLinks(card) {
  const v = Date.now();                                   // the files were made again: the browser must not show the old ones
  for (const a of card.querySelectorAll('a[href*="/files/results/tasks/"]')) a.href = `${a.href.split('?')[0]}?v=${v}`;
}
function cvMade(out) {
  const got = ['pdf', 'docx'].filter((k) => (out.files || {})[k]).map((k) => ({ pdf: 'PDF', docx: 'Word' })[k]);
  return `Made again: ${got.join(' and ') || 'the files'}${(out.files || {}).pdf_error ? ' (the PDF could not be made: the page renderer did not answer)' : ''}.`
    + ((out.notes || []).length ? ` Checks: ${out.notes.slice(0, 3).join('; ')}.` : '');
}
function jobsEl(t) {
  // (owner, 28 Nov: "Build a job finder") open postings scored 1 to 5 against the resume; each can be tailored to
  const box = h('div', { class: 'proc' });
  const d = h('details', { class: 'task__time cv__d', open: true }, h('summary', { text: 'Jobs that fit your resume' }), box);
  api(`/api/tasks/${encodeURIComponent(t.id)}/career-jobs`).then((r) => {
    const jobs = r.jobs || [];
    if (!jobs.length) { box.replaceChildren(h('p', { class: 'task__tnone', text: 'No open posting was found for these searches.' })); return; }
    box.replaceChildren(h('p', { class: 'proc__line', text: `Searched for: ${(r.queries || []).join('; ')}. Nothing was applied for.` }),
      h('ol', { class: 'jobs' }, jobs.map((j) => h('li', { class: 'job' },
        h('p', { class: 'job__fit', 'aria-label': `Fit ${j.fit} of 5` }, h('span', { class: 'job__meter', 'aria-hidden': 'true' },
          [1, 2, 3, 4, 5].map((n) => h('i', { class: n <= j.fit ? 'on' : '' }))), h('span', { class: 'mono', text: `Fit ${j.fit} of 5` })),
        h('a', { class: 'job__title', href: j.url, target: '_blank', rel: 'noopener', text: j.title || 'A posting' }),
        h('p', { class: 'job__where', text: [j.company, j.location].filter(Boolean).join(' · ') }),
        (j.reasons || []).length ? h('div', { class: 'adv adv--good' }, h('ul', { class: 'adv__list' }, j.reasons.map((x) => h('li', { text: x })))) : null,
        (j.gaps || []).length ? h('div', { class: 'adv adv--fix' }, h('h4', { class: 'proc__h', text: 'What it asks for that your resume does not show' }),
          h('ul', { class: 'adv__list' }, j.gaps.map((x) => h('li', { text: x })))) : null,
        j.read ? null : h('p', { class: 'task__tnone', text: 'Scored from the search summary: the page did not let this machine read it.' }),
        h('button', { class: 'btn', type: 'button', text: 'Tailor my resume to this one',
          onclick: () => send(`Tailor my resume to this job posting: ${j.url}`) })))));
  }).catch(() => box.replaceChildren(h('p', { class: 'task__tnone', text: 'Could not load the jobs.' })));
  return d;
}
function cvItems(items) {
  if (items.length === 1) return h('p', { class: 'cv__para', text: items[0] });     // one paragraph is not a list
  // short items (skills, tools) read better as tags than as a tall list of one-word bullets
  const short = items.length >= 3 && items.every((x) => String(x).length <= 34 && !/[.;:]/.test(String(x)));
  return short ? h('div', { class: 'cvchips' }, items.map((x) => h('span', { class: 'cvchip', text: x })))
    : h('ul', { class: 'cvlist' }, items.map((x) => h('li', { text: x })));
}
function careerEls(t) {
  if (t.kind === 'career_doc' && t.status === 'done' && (t.brief || {}).mode === 'find_jobs') return [jobsEl(t)];
  if (!(t.kind === 'career_doc' && t.status === 'done') || (t.brief || {}).mode === 'review') return [];
  // (28 Nov, owner: "make sure the ui is amazing and elegant and intuitive and on brand") one strip, three tabs, closed
  // until a tab is chosen; a second click on the open tab closes it
  const tid = encodeURIComponent(t.id);
  let changesP = null;
  const changes = () => (changesP = changesP || api(`/api/tasks/${tid}/career-changes`));
  const tabs = [['advice', 'Advice'], ...((t.brief || {}).kind === 'resume' ? [['changes', 'Changes to approve']] : []), ['fields', 'Edit fields']];
  const loaders = { advice: loadAdvice, changes: loadChanges, fields: loadFields };
  const pane = h('div', { class: 'cvtabs__pane', role: 'tabpanel', hidden: true });
  const cache = {};
  let open = '';
  const btns = tabs.map(([key, label]) => h('button', { class: 'cvtabs__tab', type: 'button', role: 'tab', 'aria-selected': 'false', 'data-key': key, text: label }));
  btns.forEach((b) => b.addEventListener('click', () => {
    const key = b.dataset.key;
    if (open === key) { open = ''; pane.hidden = true; btns.forEach((x) => x.setAttribute('aria-selected', 'false')); return; }
    open = key;
    btns.forEach((x) => x.setAttribute('aria-selected', String(x === b)));
    if (!cache[key]) { cache[key] = h('div', { class: 'cvtabs__body' }, h('p', { class: 'task__tnone', text: 'Loading.' })); loaders[key](cache[key]); }
    pane.replaceChildren(cache[key]);
    pane.hidden = false;
  }));
  return [h('section', { class: 'cvtabs', 'aria-label': 'Review and edit' },
    h('div', { class: 'cvtabs__bar', role: 'tablist' }, h('span', { class: 'cvtabs__k', text: 'Review and edit' }), btns), pane)];

  async function loadAdvice(box) {
    try {
      const a = (await changes()).advice || {};
      const sec = (title, list, tone) => ((list || []).length ? h('div', { class: `adv adv--${tone}` }, h('h4', { class: 'proc__h', text: title }),
        h('ul', { class: 'adv__list' }, list.map((s) => h('li', { text: s })))) : null);
      const parts = [sec('What works', a.strengths, 'good'), sec('Writing', a.writing, 'fix'), sec('Layout and length', a.layout, 'fix')].filter(Boolean);
      box.replaceChildren(...(parts.length ? parts : [h('p', { class: 'task__tnone', text: 'No advice was recorded for this document.' })]));
    } catch { box.replaceChildren(h('p', { class: 'task__tnone', text: 'Could not load the advice.' })); }
  }

  async function loadChanges(box) {
    try {
      const g = await changes();
      const list = g.changes || [];
      if (!list.length) { box.replaceChildren(h('p', { class: 'task__tnone', text: 'No change was proposed: the resume reads as you wrote it.' })); return; }
      const progress = h('span', { class: 'cv__progress mono', role: 'status' });
      const status = h('p', { class: 'cv__status', role: 'status' });
      const make = h('button', { class: 'btn btn--accent', type: 'button', text: 'Make Word and PDF' });
      const rows = list.map((c) => {
        const start = g.approved ? (g.approved.includes(c.id) ? 'use' : 'keep') : '';
        const row = h('article', { class: 'cvchange', 'data-id': c.id, 'data-pick': start });
        const opt = (v, label) => h('button', { class: 'cvseg__b', type: 'button', role: 'radio', 'aria-checked': String(start === v), 'data-v': v, text: label,
          onclick: () => { row.dataset.pick = v; row.querySelectorAll('.cvseg__b').forEach((x) => x.setAttribute('aria-checked', String(x.dataset.v === v))); sync(); } });
        row.append(h('header', { class: 'cvchange__head' }, h('h4', { class: 'cvchange__where', text: c.where }),
          h('div', { class: 'cvseg', role: 'radiogroup', 'aria-label': `Choose for ${c.where}` }, opt('keep', 'Keep mine'), opt('use', 'Use the change'))),
        h('div', { class: 'cv__cols' },
          h('div', { class: 'cv__side cv__was' }, h('p', { class: 'cv__label', text: 'Yours' }), c.before.length ? cvItems(c.before) : h('p', { class: 'task__tnone', text: 'Not in your resume' })),
          h('div', { class: 'cv__side cv__now' }, h('p', { class: 'cv__label', text: 'Proposed' }), cvItems(c.after))));
        return row;
      });
      function sync() {
        const done = rows.filter((r) => r.dataset.pick).length;
        make.disabled = done < rows.length;
        progress.textContent = `${done} of ${rows.length} chosen`;
        status.textContent = done < rows.length ? 'Choose Keep mine or Use the change for each.' : '';
      }
      const all = (v) => { rows.forEach((r) => r.querySelector(`.cvseg__b[data-v="${v}"]`).click()); };
      make.addEventListener('click', async () => {
        make.disabled = true;
        status.textContent = 'Making the approved version.';
        const accepted = rows.filter((r) => r.dataset.pick === 'use').map((r) => r.dataset.id);
        try {
          const res = await api(`/api/tasks/${tid}/career-changes`, { method: 'POST', json: { accepted } });
          status.textContent = `${res.approved.length} of ${res.approved.length + res.kept.length} changes used. ${cvMade(res)}`;
          cvRefreshLinks(box.closest('.task') || document);
          changesP = null;
        } catch (e) { status.textContent = `Could not make it: ${e.message || e}`; }
        make.disabled = false;
      });
      box.replaceChildren(h('p', { class: 'proc__line', text: 'Your own wording stays wherever you choose Keep mine.' }), ...rows,
        h('div', { class: 'cv__bar cv__bar--sticky' }, progress,
          h('button', { class: 'btn btn--quiet', type: 'button', text: 'Accept all', onclick: () => all('use') }),
          h('button', { class: 'btn btn--quiet', type: 'button', text: 'Keep all mine', onclick: () => all('keep') }), make), status);
      sync();
    } catch { box.replaceChildren(h('p', { class: 'task__tnone', text: 'Could not load the changes.' })); }
  }

  async function loadFields(box) {
    try {
      const f = await api(`/api/tasks/${tid}/career-fields`);
      const form = cvGroup(Object.fromEntries(Object.entries(f).filter(([k]) => k !== 'kind')), '', f.kind, true);
      const status = h('p', { class: 'cv__status', role: 'status' });
      const save = h('button', { class: 'btn btn--accent', type: 'button', text: 'Save and make Word and PDF' });
      save.addEventListener('click', async () => {
        save.disabled = true;
        status.textContent = 'Saving.';
        try {
          const res = await api(`/api/tasks/${tid}/career-fields`, { method: 'PUT', json: { form: { kind: f.kind, ...form.read() } } });
          status.textContent = `Saved. ${cvMade(res)}`;
          cvRefreshLinks(box.closest('.task') || document);
          changesP = null;
        } catch (e) { status.textContent = `Could not save: ${e.message || e}`; }
        save.disabled = false;
      });
      box.replaceChildren(h('div', { class: 'cvform' }, form.el), h('div', { class: 'cv__bar cv__bar--sticky' }, save), status);
    } catch (e) { box.replaceChildren(h('p', { class: 'task__tnone', text: `Could not load the fields: ${e.message || e}` })); }
  }
}

function taskCard(tid, opts = {}) {
  const el = h('div', { class: `task${opts.full ? ' task--full' : ''}`, 'data-task': tid },
    h('p', { class: 'task__outcome', text: 'Loading this work.' }));
  watch(tid, el, (t) => paintTask(el, t, opts));
  return el;
}

// Uplift plan WS-1: the code-computed scorecard arrives a moment after the work finishes. A failed hard check adds a
// "Needs review" pill and the failing checks to the card in place, so the result's preview is not reloaded.
function paintReview(el, t) {
  const sc = t.scorecard;
  if (!sc || el.querySelector('.task__review')) return;
  const failed = (sc.checks || []).filter((c) => c.hard && !c.passed);
  const side = el.querySelector('.task__side');
  if (failed.length && side) side.prepend(h('span', { class: 'pill pill--review', text: 'Needs review', title: failed.map((c) => c.detail).join('; ') }));
  const head = el.querySelector('.task__head');
  if (!head) return;
  const passed = (sc.checks || []).filter((c) => c.passed).length;
  const rows = (sc.checks || []).map((c) => h('li', { class: c.passed ? 'ok' : (c.hard ? 'bad' : 'soft') },
    h('b', { text: `${c.passed ? 'Passed' : (c.hard ? 'Failed' : 'Check')}: ${c.name.replace(/_/g, ' ')}` }), ` ${c.detail}`));
  if (sc.judge !== null && sc.judge !== undefined) rows.push(h('li', { class: 'soft' }, h('b', { text: 'Reviewer model:' }), ` ${Number(sc.judge).toFixed(2)} (one opinion; the checks above decide)`));
  // the owner's verdict (uplift plan WS-1 step 3): a rejection and this scorecard become a failure case for the loop
  const verdict = h('p', { class: 'task__verdict' }, 'Your verdict: ',
    h('button', { class: 'btn btn--quiet', type: 'button', onclick: async (ev) => {
      try { await api(`/api/tasks/${encodeURIComponent(t.id)}/feedback`, { method: 'POST', json: { verdict: 'accept' } });
        ev.target.closest('.task__verdict').replaceChildren('Recorded: good.'); } catch { toast('Could not record that.'); } } }, 'Good'),
    ' ',
    h('button', { class: 'btn btn--quiet', type: 'button', onclick: async (ev) => {
      const why = window.prompt('What is wrong with it? (Your words teach the studio.)', '');
      if (why === null) return;
      try { await api(`/api/tasks/${encodeURIComponent(t.id)}/feedback`, { method: 'POST', json: { verdict: 'reject', text: why } });
        ev.target.closest('.task__verdict').replaceChildren('Recorded: needs work.'); } catch { toast('Could not record that.'); } } }, 'Needs work'));
  head.after(verdict);
  head.after(h('details', { class: 'task__review', ...(failed.length ? { open: '' } : {}) },
    // a soft check that did not pass is named in the summary too (23 Nov: "All 7 checks passed" sat above an eighth, flagged)
    h('summary', { text: failed.length ? `Needs review: ${failed.length} check${failed.length > 1 ? 's' : ''} failed`
      : (!(sc.checks || []).length ? 'Not checked: no automatic check applies to this kind of work'
        : passed === (sc.checks || []).length ? `All ${passed} checks passed`
        : `${passed} of ${(sc.checks || []).length} checks passed; ${(sc.checks || []).length - passed} to look at`) }),
    h('ul', null, rows)));
}

// QA 25 Nov (E1, E5): a running card is updated in place. It used to be rebuilt on every poll, which closed
// "Details" under the reader's cursor and replayed the entry animation of every row in the live view.
function setText(node, s) { if (node && node.textContent !== s) node.textContent = s; }
function stepsSig(t) { return JSON.stringify([t.status, (t.nodes || []).map((n) => [n.specialist, n.state, n.model, n.expected_s, !!n.summary])]); }

function paintTask(el, t, opts) {
  if (el.dataset.painted === 'done' && t.status === 'done') { paintReview(el, t); return; }   // results stay put; no iframe reloads
  const liveNow = t.status === 'running' || t.status === 'queued';
  if (liveNow && el.dataset.painted === t.status && el._parts && el._parts.pre.isConnected) {
    const q = el._parts;
    setText(q.title, P.taskTitle(t, S.engById.get(t.engagement_id)));
    setText(q.detail, P.taskDetail(t) || P.kindOfTask(t).label);
    setText(q.spend, `${P.usd(t.spent_usd)} so far`);
    const sig = stepsSig(t);
    if (sig !== q.sig) {
      const fresh = pipelineEl(t);
      q.pipe.replaceWith(fresh);
      q.pipe = fresh;
      q.sig = sig;
    } else {
      const working = (t.nodes || []).filter((n) => n.state === 'running').pop();
      setText(q.pipe.querySelector('.orc__said'), working && working.summary ? working.summary : '');
    }
    setText(q.pre, rawTask(t));
    return;
  }
  const wasOpen = new Set([...el.querySelectorAll('details[open] > summary')].map((s) => s.textContent));
  el.dataset.painted = t.status;
  const k = P.kindOfTask(t);
  const eng = S.engById.get(t.engagement_id);
  const st = P.taskState(t.status);
  const spend = P.isTerminal(t.status) ? `Cost ${P.usd(t.spent_usd)}` : `${P.usd(t.spent_usd)} so far`;

  const titleEl = h('p', { class: 'task__title', text: P.taskTitle(t, eng) });
  const detailEl = h('p', { class: 'task__detail', text: P.taskDetail(t) || k.label });
  const spendEl = h('span', { class: 'task__spend mono', text: spend });
  const head = h('div', { class: 'task__head' },
    h('div', { class: 'task__ic', title: k.label }, icon(k.icon)),
    h('div', null, titleEl, detailEl),
    h('div', { class: 'task__side' },
      h('span', { class: `pill pill--${st.key}`, text: st.word }),
      spendEl));

  const pipe = pipelineEl(t);
  const kids = [head, pipe];

  if (t.status === 'stopping') {
    kids.push(h('p', { class: 'task__outcome', text: 'Stopping after the current step. What it has written so far is kept.' }));
  } else if (t.status === 'running' || t.status === 'queued') {
    kids.push(h('p', { class: 'task__outcome' },
      t.status === 'queued' ? 'Waiting to start. ' : h('span', null, 'Working for ', h('span', { class: 'mono', 'data-since': String(t.created), text: P.duration(Date.now() / 1000 - t.created) }), '. '),
      'You can keep talking; this card updates by itself.'));
    // enhancement plan B4: a Stop the server confirms; the card shows "Stopping" until the step in flight returns
    const stopBtn = h('button', { class: 'btn btn--quiet', type: 'button', onclick: async () => {
      stopBtn.disabled = true;
      try {
        await api(`/api/tasks/${encodeURIComponent(t.id)}/stop`, { method: 'POST' });
        toast('Stopping after the current step.');
      } catch (e) {
        toast((e && e.message) || 'Could not stop it.');
      }
      refreshTask(t.id);
    } }, icon('close', 'ic--sm'), 'Stop');
    kids.push(h('div', { class: 'task__actions' }, stopBtn));
    const feed = liveEl(t);
    if (feed) kids.push(feed);
  } else if (t.status === 'done') {
    kids.push(h('p', { class: 'task__outcome' }, h('b', { text: `${t.kind === 'audio_overview' && audioReady(t) ? 'Audio ready' : k.ready}. ` }), P.outcome(t)));
    if ((t.kind === 'research_report' && !P.isEvidence(t)) || t.kind === 'artifact') kids.push(checksEl(t, opts));
    if (opts.full) kids.push(actionsEl(t, opts), resultEl(t, opts));
    else kids.push(resultEl(t, opts), actionsEl(t, opts));
    kids.push(feedbackEl(t));
    const next = P.nextAfterTask(t);
    if (next.length) kids.push(suggestEl(next, 'What next', t.engagement_id));
  } else if (t.status === 'failed' || t.status === 'stopped') {
    // enhancement plan B4: Try again starts the same task with the same budget (it used to re-ask in words and drop it)
    const retryBtn = h('button', { class: 'btn btn--warn', type: 'button', onclick: async () => {
      retryBtn.disabled = true;
      try {
        const r = await api(`/api/tasks/${encodeURIComponent(t.id)}/retry`, { method: 'POST' });
        if (r.task_id) {
          toast('Started again with the same budget.');
          el.replaceWith(taskCard(r.task_id, opts));
        } else if (r.approval_row) {
          toast('Waiting for your approval to spend that budget again.');
          el.replaceWith(approvalCard(r.approval_row));
        }
        refreshAll();
      } catch (e) {
        retryBtn.disabled = false;
        toast((e && e.message) || 'Could not start it again.');
      }
    } }, icon('retry', 'ic--sm'), 'Try again');
    kids.push(h('div', { class: 'task__fail' }, h('p', { text: P.failure(t) }), retryBtn));
  }
  kids.push(...careerEls(t));                    // 28 Nov: advice, changes to approve, the form editor
  const det = detailsEl('Details', rawTask(t));
  // 28 Nov: how this was made, live while it runs, with where the time went and the raw details inside it
  kids.push(processEl(t, [P.isTerminal(t.status) ? timeEl(t) : null, det].filter(Boolean)));
  el.replaceChildren(...kids);
  el.querySelectorAll('details > summary').forEach((s) => { if (wasOpen.has(s.textContent)) s.parentElement.open = true; });
  el._parts = liveNow ? { title: titleEl, detail: detailEl, spend: spendEl, pipe, sig: stepsSig(t), pre: det.querySelector('pre') } : null;
  if (t.status === 'done') paintReview(el, t);
}

function pipelineEl(t) { return taskFlow(t); }

// Field test 23 Nov (Gap 2): what a running task has found so far, shown as it arrives. Research writes live.json
// (sources as they are read, findings as their quotes are checked); themes write themes.json as each batch is named.
// One element per task survives the card's repaints, so rows already shown do not flash.
const liveEls = new Map();
function liveEl(t) {
  if (!['research_report', 'themes'].includes(t.kind)) return null;
  if (liveEls.has(t.id)) return liveEls.get(t.id);
  const el = h('div', { class: 'livefeed', 'aria-live': 'polite' });
  liveEls.set(t.id, el);
  const seen = new Set();
  const section = (key, title) => {
    let box = el.querySelector(`[data-live="${key}"]`);
    if (!box) {
      box = h('div', { class: 'livefeed__sec', 'data-live': key }, h('p', { class: 'livefeed__head', text: title }), h('ul', { class: 'livefeed__list' }));
      el.append(box);
    }
    return box;
  };
  const add = (key, title, id, node, count, open) => {
    const box = section(key, title);
    setText(box.querySelector('.livefeed__head'), count);
    if (seen.has(`${key}:${id}`)) return;
    seen.add(`${key}:${id}`);
    node.classList.add('livefeed__row');
    node.dataset.new = '';
    node.addEventListener('animationend', () => { delete node.dataset.new; }, { once: true });
    if (open) {                                   // the row opens for reading; the run carries on
      node.classList.add('livefeed__row--open');
      node.tabIndex = 0;
      node.setAttribute('role', 'button');
      node.addEventListener('click', open);
      node.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); open(); } });
    }
    box.querySelector('ul').prepend(node);
  };
  const eid = t.engagement_id;
  let subjectsSig = '';
  let themesSig = '';
  const poll = async () => {
    const cur = S.full.get(t.id) || t;
    if (!el.isConnected && seen.size) { if (P.isTerminal(cur.status)) { clearInterval(timer); liveEls.delete(t.id); } return; }
    try {
      if (t.kind === 'themes') {
        const d = await api(taskFile(t, 'themes.json'));
        (d.themes || []).forEach((th) => add('themes', '', th.id, h('li', null,
          h('b', { text: th.name }), h('span', { text: ` ${th.passages} passages, ${(th.sources || []).length} source${(th.sources || []).length === 1 ? '' : 's'}` }),
          th.quote ? h('q', { text: th.quote.slice(0, 180) }) : null),
          `${(d.themes || []).length} of ${d.clusters || (d.themes || []).length} themes named so far`,
          () => openTheme(eid, th)));
      } else {
        const d = await api(taskFile(t, 'live.json'));
        if (d.note) {
          let note = el.querySelector('.livefeed__note');
          if (!note) { note = h('p', { class: 'livefeed__note' }); el.prepend(note); }
          setText(note, d.note);
        }
        // (28 Nov, owner) the themes so far: findings grouped by meaning as they are pulled, each titled by its most
        // central finding; open one to read its quotes and sources and ask about it while the run carries on
        const tsig = JSON.stringify((d.themes || []).map((x) => [x.name, x.passages]));
        if ((d.themes || []).length && tsig !== themesSig) {
          themesSig = tsig;
          const fresh = !el.querySelector('[data-live="themes"]');
          const box = section('themes', '');
          setText(box.querySelector('.livefeed__head'), 'Themes so far');
          box.querySelector('ul').replaceChildren(...d.themes.map((th) => h('li', {
            class: 'livefeed__row livefeed__row--open livefeed__theme', role: 'button', tabindex: '0', title: 'Open to read its quotes and sources, and ask about it',
            onclick: () => openTheme(eid, th),
            onkeydown: (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); openTheme(eid, th); } } },
            h('b', { text: th.name }),
            h('span', { text: ` ${th.passages} finding${th.passages === 1 ? '' : 's'}, ${(th.sources || []).length} source${(th.sources || []).length === 1 ? '' : 's'}` }))));
          if (fresh) el.prepend(box);
        }
        const sig = JSON.stringify(d.subjects || []);
        if ((d.subjects || []).length && sig !== subjectsSig) {   // drawn again only when the subjects changed
          subjectsSig = sig;
          const fresh = !el.querySelector('[data-live="subjects"]');
          const box = section('subjects', '');
          setText(box.querySelector('.livefeed__head'), 'Subjects recurring across the sources so far');
          box.querySelector('ul').replaceChildren(h('li', { class: 'livefeed__subjects' }, d.subjects.map((x) =>
            h('button', { class: 'livefeed__subject', type: 'button', title: `${x.sources} sources. Open to read where they mention it.`, onclick: () => openSubject(eid, x.subject) },
              x.subject, h('i', { text: String(x.sources) })))));
          if (fresh) el.prepend(box);
        }
        (d.findings || []).forEach((f, i) => add('findings', '', i, h('li', null, h('b', { text: f.claim }),
          f.quote ? h('q', { text: f.quote.slice(0, 200) }) : null, h('span', { text: ` ${f.source}` })),
          `${(d.findings || []).length} findings checked against their sources so far`,
          f.source_id ? () => openSource(eid, f.source_id, {}, f.quote || '', f.claim || '') : null));
        (d.sources || []).forEach((s, i) => add('sources', '', i, h('li', null, h('b', { text: s.title }),
          h('span', { text: [s.publisher, s.date ? dayOf(s.date) : 'undated', s.pack && s.pack !== 'general' ? 'data pack' : ''].filter(Boolean).join(' · ') })),
          `${(d.sources || []).length} sources read so far`,
          s.id ? () => openSource(eid, s.id, s) : null));
      }
    } catch { /* nothing written yet */ }
    if (P.isTerminal(cur.status)) { clearInterval(timer); liveEls.delete(t.id); }
  };
  const timer = setInterval(poll, 4000);
  setTimeout(poll, 600);
  return el;
}

function dayOf(d) {
  const x = new Date(`${String(d).slice(0, 10)}T12:00:00`);
  return Number.isNaN(x.getTime()) ? String(d) : x.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' });
}

// ---- reading while work runs (QA 25 Nov, E1): a source in full, where a subject is mentioned, a theme, and a box to
// ask about what is open. None of it touches the run: the text is what the engagement already holds, and a question
// takes one turn on the card (or runs on the processor) while the work carries on.
function askBox(eid, scope) {
  const log = h('div', { class: 'reading__answers', 'aria-live': 'polite' });
  const input = h('textarea', { class: 'reading__q', rows: '2', placeholder: scope.placeholder, 'aria-label': scope.label });
  const send = h('button', { class: 'btn', type: 'button' }, 'Ask');
  const go = async () => {
    const q = input.value.trim();
    if (q.length < 3) return;
    send.disabled = true;
    input.value = '';
    const slot = h('p', { class: 'passage__note', text: 'Reading. Work that is running carries on.' });
    log.prepend(h('div', { class: 'reading__qa' }, h('p', { class: 'reading__asked', text: q }), slot));
    try {
      const r = await api(`/api/engagements/${encodeURIComponent(eid)}/ask`, { method: 'POST', json: { question: q, source_ids: scope.source_ids || [], subject: scope.subject || '' } });
      slot.replaceWith(h('div', { class: 'reading__reply', md: P.scrubIds ? P.scrubIds(r.reply || '') : (r.reply || '') }));
    } catch (e) {
      slot.textContent = (e && e.message) || 'The question could not be answered just now.';
    }
    send.disabled = false;
  };
  send.addEventListener('click', go);
  input.addEventListener('keydown', (e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); go(); } });
  return h('section', { class: 'reading__ask' }, h('p', { class: 'livefeed__head', text: scope.label }),
    h('div', { class: 'reading__askrow' }, input, send), log);
}

function markIn(text, needle) {
  const i = needle ? text.toLowerCase().indexOf(needle.toLowerCase()) : -1;
  if (i < 0) return h('p', { class: 'reading__para', text });
  return h('p', { class: 'reading__para' }, text.slice(0, i), h('mark', { text: text.slice(i, i + needle.length) }), text.slice(i + needle.length));
}

async function openSource(eid, sid, meta = {}, quote = '', claim = '') {
  const body = h('div', { class: 'cite-sheet reading' }, h('p', { text: 'Loading the source.' }));
  openSheet({ title: 'Source', size: 'work', body });
  let s;
  try {
    s = await api(`/api/engagements/${encodeURIComponent(eid)}/reading?source=${encodeURIComponent(sid)}`);
  } catch {
    body.replaceChildren(h('p', { text: 'This source is not held yet. Try again in a moment.' }));
    return;
  }
  const date = s.date || meta.date || '';
  const line = [s.publisher || meta.publisher, date ? dayOf(date) : 'undated'].filter(Boolean).join(' · ');
  const url = s.url || meta.url || '';
  const head = h('header', { class: 'cite-sheet__head' },
    h('h3', { class: 'cite-sheet__title', text: s.title }),
    h('p', { class: 'cite-sheet__meta', text: line }),
    /^https?:/.test(url) ? h('a', { href: url, target: '_blank', rel: 'noopener noreferrer', class: 'linkbtn' }, 'Open the original') : null,
    claim ? h('p', { class: 'cite-sheet__claim', text: `Finding: ${claim}` }) : null);
  const paras = String(s.text || '').split(/\n\s*\n|\n/).map((x) => x.trim()).filter(Boolean);
  const short = quote ? quote.slice(0, 80) : '';
  const text = h('article', { class: 'reading__text' }, paras.map((x) => markIn(x, x.toLowerCase().includes(quote.toLowerCase()) ? quote : short)));
  body.replaceChildren(head, askBox(eid, { source_ids: [sid], label: 'Ask about this source', placeholder: 'What does this source say about ...' }), text);
  const hit = text.querySelector('mark');
  if (hit) hit.scrollIntoView({ block: 'center' });
}

async function openSubject(eid, subject) {
  const body = h('div', { class: 'cite-sheet reading' }, h('p', { text: 'Finding where the sources mention it.' }));
  openSheet({ title: 'Subject', size: 'work', body });
  let d;
  try {
    d = await api(`/api/engagements/${encodeURIComponent(eid)}/mentions?subject=${encodeURIComponent(subject)}`);
  } catch {
    body.replaceChildren(h('p', { text: 'The sources could not be read just now. Try again in a moment.' }));
    return;
  }
  const rows = (d.sources || []).map((x) => h('li', { class: 'reading__src' },
    h('button', { class: 'linkbtn reading__srcbtn', type: 'button', onclick: () => openSource(eid, x.source_id, x, (x.sentences || [])[0] || '') }, x.title),
    (x.sentences || []).map((q) => { const n = markIn(q, subject); n.className = 'reading__sentence'; return n; })));
  body.replaceChildren(
    h('header', { class: 'cite-sheet__head' }, h('h3', { class: 'cite-sheet__title', text: subject }),
      h('p', { class: 'cite-sheet__meta', text: `${rows.length} source${rows.length === 1 ? '' : 's'} read so far mention it` })),
    askBox(eid, { subject, label: 'Ask about this subject', placeholder: `What do the sources say about ${subject}?` }),
    rows.length ? h('ul', { class: 'reading__list' }, rows) : h('p', { class: 'passage__note', text: 'No source read so far names it in a full sentence.' }));
}

function openTheme(eid, th) {
  const ids = (th.sources || []).map((x) => (typeof x === 'string' ? x : x && x.id)).filter(Boolean);
  const body = h('div', { class: 'cite-sheet reading' },
    h('header', { class: 'cite-sheet__head' }, h('h3', { class: 'cite-sheet__title', text: th.name }),
      h('p', { class: 'cite-sheet__meta', text: `${th.passages} passages from ${ids.length} source${ids.length === 1 ? '' : 's'}` }),
      th.summary ? h('p', { class: 'reading__para', text: th.summary }) : null),
    askBox(eid, { source_ids: ids.slice(0, 12), subject: th.name, label: 'Ask about this theme', placeholder: 'What is behind this theme?' }),
    (th.quotes || (th.quote ? [{ quote: th.quote }] : [])).length ? h('ul', { class: 'reading__list' },
      (th.quotes || [{ quote: th.quote }]).map((q) => h('li', { class: 'reading__src' },
        h('blockquote', { class: 'reading__sentence', text: `"${typeof q === 'string' ? q : q.quote}"` }),
        q && q.source_id ? h('button', { class: 'linkbtn', type: 'button', onclick: () => openSource(eid, q.source_id, {}, q.quote || '') }, q.source || 'Open its source') : null))) : null,
    ids.length ? h('div', null, h('p', { class: 'livefeed__head', text: 'Sources behind it' }),
      h('ul', { class: 'reading__list' }, ids.map((sid) => h('li', null,
        h('button', { class: 'linkbtn', type: 'button', onclick: () => openSource(eid, sid) }, `Open source ${sid}`))))) : null);
  openSheet({ title: 'Theme', size: 'work', body });
}

function rawTask(t) {
  // What is happening, in words (QA 25 Nov, E5): each step, its state, how long, and the model answering right now.
  const now = Date.now() / 1000;
  const lines = [`${P.kindOfTask(t).label}: ${P.taskState(t.status).word.toLowerCase()}`];
  if (t.summary) lines.push(`Summary: ${t.summary}`);
  if (t.error) lines.push(`Error: ${t.error}`);
  const nodes = t.nodes || [];
  if (nodes.length) lines.push('', 'Steps');
  for (const n of nodes) {
    const took = n.started ? P.duration((n.finished || now) - n.started) : '';
    const state = n.state === 'running' ? `working now, ${took} so far` : n.state === 'done' ? `done in ${took}` : n.state;
    lines.push(`${n.specialist}: ${state}`);
    if (n.model) lines.push(`   ${n.state === 'running' ? 'model answering' : 'answered by'}: ${n.model}`);
    if (n.summary) lines.push(`   ${n.summary}`);
    if (n.error) lines.push(`   error: ${n.error}`);
  }
  lines.push('', `Reference: task ${t.id}, engagement ${t.engagement_id}`);
  return lines.join('\n');
}

function resultEl(t, opts) {
  const wrap = h('div', { class: 'result' });
  const view = `/api/tasks/${encodeURIComponent(t.id)}/view`;
  const k = P.kindOfTask(t);
  if (t.kind === 'research_report' && !P.isEvidence(t)) {
    const md = h('div', { class: 'md' }, h('p', { text: 'Loading the report.' }));
    const reader = h('article', { class: `reader${opts.full ? '' : ' reader--clip'}`, 'data-eid': t.engagement_id }, md);
    if (opts.full) {
      const toc = h('nav', { class: 'toc', 'aria-label': 'Contents' });
      wrap.append(h('div', { class: 'readerwrap' }, reader, toc));
      getReport(t.id).then((text) => {
        md.innerHTML = renderMarkdown(P.scrubIds(text));              // escaped by the renderer
        const hs = [...md.querySelectorAll('h3, h4')];
        toc.replaceChildren(h('p', { class: 'toc__title', text: 'Contents' }), ...hs.map((hd, i) => {
          hd.id = `sec-${t.id.slice(-6)}-${i}`;
          return h('a', { href: `#${hd.id}`, 'data-level': hd.tagName === 'H3' ? '2' : '3', text: hd.textContent,
            onclick: (e) => { e.preventDefault(); hd.scrollIntoView({ behavior: 'smooth', block: 'start' }); } });
        }));
      }).catch(() => { md.replaceChildren(h('p', { text: 'The report could not be loaded. Close this and open it again.' })); });
    } else {
      wrap.append(reader);
      getReport(t.id).then((text) => {
        const cut = text.split('\n').slice(0, 26).join('\n');
        md.innerHTML = renderMarkdown(P.scrubIds(cut));               // escaped by the renderer
      }).catch(() => { md.replaceChildren(h('p', { text: 'The report could not be loaded.' })); });
    }
  } else if (t.kind === 'transcript' || P.isEvidence(t)) {
    const list = h('ul', { class: 'findings' }, h('li', { class: 'finding', text: 'Loading the findings.' }));
    wrap.append(list);
    Promise.all([getFindings(t.id), sourceMeta(t.engagement_id)]).then(([d, meta]) => {
      // sources-only evidence (a themes plan stops at collection): the card lists the sources it read
      const all = d.findings || (d.sources || []).filter((s) => s.currency || s.date || s.pack || s.publisher)
        .map((s) => ({ claim: s.title || s.id, quote: '', source_id: s.id }));
      const shown = opts.full ? all : all.slice(0, 3);
      // QA 25 Nov (E2): every finding names its publication, the article, its date, and opens the source at the quote
      list.replaceChildren(...shown.map((f) => {
        const s = meta[f.source_id] || {};
        const name = String(s.title || '').replace(/^[^:]{2,48}: /, (m) => (s.publisher && m.startsWith(s.publisher) ? '' : m));
        const cite = [f.speaker, s.publisher, name, s.date ? dayOf(s.date) : (s.title ? 'undated' : '')].filter(Boolean).join(' · ');
        return h('li', { class: 'finding' },
          h('p', { class: 'finding__claim', text: f.claim || '' }),
          f.quote ? h('blockquote', { class: 'finding__quote', text: f.quote }) : null,
          h('p', { class: 'finding__who' }, cite || 'Source not named',
            f.source_id ? h('button', { class: 'linkbtn finding__open', type: 'button', onclick: () => openSource(t.engagement_id, f.source_id, s, f.quote || '', f.quote ? f.claim || '' : '') }, 'Open the source') : null));
      }));
      if (!opts.full && all.length > shown.length) {
        list.append(h('li', null, h('button', { class: 'btn btn--quiet', type: 'button', onclick: () => openTask(t.id) }, `See all ${all.length} findings`)));
      }
    }).catch(() => { list.replaceChildren(h('li', { class: 'finding', text: 'The findings could not be loaded.' })); });
  } else if (t.kind === 'diagram') {
    const src = taskFile(t, pictureName(t));
    wrap.append(h('a', { class: 'picture', href: src, target: '_blank', rel: 'noopener noreferrer', title: 'Open the picture full size' },
      h('img', { src: `${src}?v=${encodeURIComponent(t.updated || '')}`, alt: P.taskTitle(t, S.engById.get(t.engagement_id)), loading: 'lazy' })));
    wrap.append(mindTree(t.id));           // a mind map can also be explored: branches, sentences, the passages behind them
  } else if (['journey_map', 'deck', 'social', 'themes', 'datatable', 'audio_overview', 'video_transcript', 'career_doc'].includes(t.kind)) {
    if (t.kind === 'audio_overview') wrap.append(audioEl(t));
    // the version stamp makes a re-rendered deck (a brand switch) load fresh instead of from the cache
    // A journey map's page is laid out by code from escaped text and carries its own small script (lanes on and off,
    // a phase brought forward). It runs in a sandbox that allows scripts and nothing else: no same-origin, and the
    // page's policy refuses every connection. The other exhibits have no script and keep the empty sandbox.
    wrap.append(h('iframe', { class: 'frame', src: `${view}?v=${encodeURIComponent(t.updated || '')}`, sandbox: `${t.kind === 'journey_map' ? 'allow-scripts ' : ''}allow-popups allow-popups-to-escape-sandbox`, title: k.label, loading: 'lazy', referrerpolicy: 'no-referrer' }));
  } else if (t.kind === 'artifact') {
    wrap.append(h('iframe', { class: 'frame', src: view, title: k.label, loading: 'lazy', referrerpolicy: 'no-referrer' }));
  } else if (t.kind === 'prototype') {
    // The wrapper page sandboxes the prototype itself (see the note at the top of this file).
    wrap.append(h('div', { class: 'framecrop' }, h('iframe', { class: 'frame', src: `${view}?embed=1`, title: 'Prototype', loading: 'lazy', referrerpolicy: 'no-referrer' })));
  }
  return wrap;
}

// id -> {title, publisher, date, url} for every source an engagement holds (the Sources panel's own list)
const metaCache = new Map();
function sourceMeta(eid) {
  const hit = metaCache.get(eid);
  if (hit && Date.now() - hit.at < 20000) return hit.p;
  const pr = api(`/api/engagements/${encodeURIComponent(eid)}/sources`)
    .then((d) => Object.fromEntries((d.sources || []).filter((s) => s.id).map((s) => [s.id, s])))
    .catch(() => ({}));
  metaCache.set(eid, { at: Date.now(), p: pr });
  return pr;
}

const sourceCache = new Map();
function sourceTitles(eid) {
  if (!sourceCache.has(eid)) {
    sourceCache.set(eid, api(`/api/engagements/${encodeURIComponent(eid)}/files/results/uploaded_sources.json`)
      .then((d) => Object.fromEntries((d.sources || []).map((s) => [s.id, s.title])))
      .catch(() => ({})));
  }
  return sourceCache.get(eid);
}

const OPEN_WORDS = {
  research_report: 'Read the full report', journey_map: 'Open the journey map', deck: 'Open the deck',
  social: 'Open the analysis', transcript: 'See all findings', prototype: 'Open the prototype full size',
  artifact: 'Open the document', themes: 'Open the themes', diagram: 'Open the picture and its sources',
  datatable: 'Open the table', career_doc: 'Open the document', audio_overview: 'Open the transcript', video_transcript: 'Open the transcript',
};

// Files a studio output keeps in its task folder (served by the engagement files route).
function taskFile(t, name) {
  return `/api/engagements/${encodeURIComponent(t.engagement_id)}/files/results/tasks/${encodeURIComponent(t.id)}/${name}`;
}
function pictureName(t) {
  return ((t.brief && t.brief.mode) === 'infographic' || /infographic/i.test(t.summary || '')) ? 'infographic.png' : 'diagram.png';
}
function audioReady(t) { return /^Audio ready/.test(t.summary || ''); }

// Plan Part 6, S1: the voices play in the card once rendered; until then one button asks for the approval with its price.
function audioEl(t) {
  if (audioReady(t)) {
    // the voices, and the same voices over the engagement's slides as a video overview (made on request)
    const video = h('button', { class: 'btn btn--quiet', type: 'button', title: 'The voices over this engagement\u2019s newest slides, as an MP4' },
      icon('video', 'ic--sm'), 'Video overview');
    // 22 Nov: the button used to fetch the whole MP4 and save it with no sign of progress, so the owner saw a video
    // that did not load. It now says what is happening, then plays the video in the card with a download link.
    const holder = h('div', { class: 'videowrap' });
    video.addEventListener('click', async () => {
      video.disabled = true;
      const url = `/api/tasks/${encodeURIComponent(t.id)}/video`;
      holder.replaceChildren(h('p', { class: 'muted', text: 'Making the video overview on this machine. The first time takes about two minutes.' }));
      try {
        const r = await fetch(url, { method: 'HEAD' });
        if (!r.ok) { holder.replaceChildren(); toast('The video overview could not be made.'); return; }
        holder.replaceChildren(
          h('video', { src: url, controls: true, preload: 'metadata', playsinline: true, style: 'width:100%;max-width:960px;border-radius:4px;background:#000' }),
          h('a', { href: url, download: 'video-overview.mp4', class: 'btn btn--quiet', text: 'Download the MP4' }));
      } catch { holder.replaceChildren(); toast('The video overview could not be made.'); } finally { video.disabled = false; }
    });
    return h('div', { class: 'audiowrap' },
      h('audio', { class: 'player', controls: true, preload: 'none', src: `${taskFile(t, 'audio.mp3')}?v=${encodeURIComponent(t.updated || '')}` }), video, holder);
  }
  if (t.status !== 'done') return h('span');
  const btn = h('button', { class: 'btn btn--accent', type: 'button', onclick: async () => {
    btn.disabled = true;
    try {
      const out = await api(`/api/tasks/${encodeURIComponent(t.id)}/audio`, { method: 'POST' });
      if (out.approval === 'pending') toast(`Approve the voices on the approval card${out.estimate_usd ? ` (about ${Number(out.estimate_usd).toFixed(2)} USD)` : ''}.`);
      else if (out.rendering) {
        // the card says so itself and repaints when the voices exist (audio_rendered event); no reload needed
        toast('The voices are being made on this machine. The player appears on this card when they are ready.');
        btn.replaceChildren(icon('transcript', 'ic--sm'), 'Making the voices (a few minutes)');
        return;
      }
      else if (out.rendered) { await refreshTask(t.id); toast('The audio overview is ready to play.'); }
      else toast(out.message || out.error || 'The voices could not be rendered.');
    } catch (e) {
      toast((e && e.message) || 'The voices could not be rendered.');
    }
    btn.disabled = false;
  } }, icon('transcript', 'ic--sm'), 'Make the audio');
  return h('div', { class: 'audiorow' }, btn, h('span', { class: 'audiorow__note', text: 'The script is checked. The voices ask for your approval first.' }));
}

// Enhancement plan B7: the reviewer's verdict as one of three labels, with every check in plain words.
function checksEl(t, opts) {
  const wrap = h('div', { class: 'checks' }, h('p', { class: 'checks__head', text: 'Loading the checks.' }));
  api(`/api/tasks/${encodeURIComponent(t.id)}/verification`).then((v) => {
    if (!v || v.verified === false) throw new Error('no check record');
    const lv = P.checkLevel(v);
    const lines = P.checkLines(v);
    const who = v.judge && v.judge.judge_model ? `Reviewed by ${v.judge.judge_model}, a model from a different vendor than the writer.`
      : 'Checked by the rules in code: every quote found in its source, citations and wording. Ask for a deep review to add a second model.';
    const head = h('div', { class: 'checks__head' }, h('span', { class: `pill pill--${lv.key}`, text: lv.word }),
      h('span', { class: 'checks__count', text: lv.open ? `${lv.open} point${lv.open === 1 ? '' : 's'} to look at` : 'Nothing open' }));
    const list = h('ul', { class: 'checks__list' }, lines.map((l) => h('li', { class: `check check--${l.pass ? 'pass' : 'open'}` },
      icon(l.pass ? 'check' : 'close', 'ic--sm'),
      h('div', null, h('p', { class: 'check__text', text: l.text }), l.why ? h('p', { class: 'check__why', text: l.why }) : null))));
    // replaceChildren writes the word "null" for a null argument, so an absent repair row is left out (30 Nov)
    wrap.replaceChildren(...[head, repairEl(t, v), h('details', { class: 'checks__details', open: !!opts.full && lv.key !== 'done' },
      h('summary', { text: 'See every check' }), who ? h('p', { class: 'check__why', text: who }) : null, list)].filter(Boolean));
  }).catch(() => { wrap.replaceChildren(h('p', { class: 'checks__head', text: 'The checks for this report are not available.' })); });
  return wrap;
}

// (29 Nov) The repair code makes on its own (while the computer is idle, or now on request): figures moved into their
// sources' own words. The card says what was done and when, keeps the version before, and offers Undo.
function repairEl(t, v) {
  const last = (v.repairs || []).slice(-1)[0];
  const figures = (v.deterministic_findings || []).filter((f) => f.rule === 'naked-number').length;
  if (!last && !figures) return null;
  const row = h('div', { class: 'repair' });
  if (last && !v.undone) {
    const when = new Date(last.at * 1000).toLocaleString([], { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
    const did = [];
    if (last.fixed) did.push(`${plural(last.fixed, 'figure')} moved into the source's own words`);
    if (last.removed) did.push(`${plural(last.removed, 'sentence')} with a figure no source holds taken out`);
    if (last.cleared_by_rule) did.push(`${plural(last.cleared_by_rule, 'flag')} on dates or timepoints closed`);
    const by = last.by === 'idle' ? 'while the computer was idle' : 'when you asked';
    row.append(h('p', { class: 'repair__line', text: `Repaired ${when}, ${by}: ${did.join('; ') || 'checked again'}.` }));
    if (last.fixed || last.removed) {
      row.append(h('button', { class: 'btn btn--quiet', type: 'button', text: 'Undo', onclick: async (ev) => {
        ev.target.disabled = true;
        try { await api(`/api/tasks/${encodeURIComponent(t.id)}/repair/undo`, { method: 'POST' }); toast('The version before the repair is back.'); refreshTask(t.id); }
        catch (e) { ev.target.disabled = false; toast((e && e.message) || 'That could not be undone.'); }
      } }));
    }
  }
  if (figures && t.kind === 'research_report') {
    row.append(h('button', { class: 'btn btn--quiet', type: 'button', text: 'Fix these points', onclick: async (ev) => {
      ev.target.disabled = true;
      try {
        const r = await api(`/api/tasks/${encodeURIComponent(t.id)}/repair`, { method: 'POST' });
        const done = (r.fixed || 0) + (r.removed || 0) + (r.cleared || 0);
        toast(done ? `Fixed ${plural(done, 'point')}; ${r.open ? `${plural(r.open, 'point')} still open` : 'nothing open now'}.`
          : 'No figure here could be matched to a source sentence, so the points stay open.');
        refreshTask(t.id);
      } catch (e) { ev.target.disabled = false; toast((e && e.message) || 'The repair could not run.'); }
    } }));
  }
  return row.childNodes.length ? row : null;
}

// Owner 2026-11-19: every finished artifact downloads as pictures, a PDF and 16:9 PowerPoint slides. The file is made
// on the server (the first time can take a minute for a long page), so the button says it is working until it arrives.
const EXPORTS = [['png', 'Image'], ['pdf', 'PDF'], ['pptx', 'PowerPoint']];
const EXPORT_KINDS = ['research_report', 'journey_map', 'deck', 'social', 'transcript', 'prototype', 'artifact', 'themes',
  'diagram', 'datatable', 'audio_overview', 'video_transcript', 'career_doc'];
// A file made on the server, saved under the server's name; the button says it is working until the file arrives.
// (28 Nov) shared by the task card's downloads and the Library's.
async function fetchDownload(url, word, btn, fallback, init) {
  btn.disabled = true;
  btn.setAttribute('aria-busy', 'true');
  const label = btn.querySelector('.dl__word');
  if (label) label.textContent = 'Preparing';
  try {
    const r = await fetch(url, init);
    if (!r.ok) {
      const body = await r.json().catch(() => ({}));
      throw new Error(body.detail || `The ${word} could not be made.`);
    }
    const blob = await r.blob();
    const cd = r.headers.get('Content-Disposition') || '';
    const m = cd.match(/filename\*=UTF-8''([^;]+)/) || cd.match(/filename="([^"]+)"/);
    const name = m ? decodeURIComponent(m[1]) : fallback;
    const href = URL.createObjectURL(blob);
    const a = h('a', { href, download: name, hidden: true });
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(href), 60000);
  } catch (e) {
    toast((e && e.message) || `The ${word} could not be made.`);
  } finally {
    btn.disabled = false;
    btn.removeAttribute('aria-busy');
    if (label) label.textContent = word;
  }
}
function downloadExport(t, fmt, word, btn) {
  return fetchDownload(`/api/tasks/${encodeURIComponent(t.id)}/export/${fmt}`, word, btn, `${t.kind}.${fmt}`);
}
function downloadsEl(t) {
  return h('div', { class: 'dl', role: 'group', 'aria-label': 'Download' },
    h('span', { class: 'dl__label' }, icon('download', 'ic--sm'), 'Download'),
    ...EXPORTS.map(([fmt, word]) => {
      const b = h('button', { class: 'dl__btn', type: 'button', title: fmt === 'pptx' ? '16:9 slides' : (fmt === 'png' ? 'PNG pictures' : 'PDF pages') },
        h('span', { class: 'dl__word', text: word }));
      b.addEventListener('click', () => downloadExport(t, fmt, word, b));
      return b;
    }));
}

// (1 Dec, owner: "edit and regenerate each image after the decks are created") The deck's generated pictures, closed
// until asked for: each with the request it was made from, which can be edited, and one button to make it again.
function picturesEl(t) {
  const list = h('div', { class: 'pix__list' });
  const box = h('details', { class: 'pix' }, h('summary', { class: 'btn pix__open' }, icon('image', 'ic--sm'), 'Change a picture'), list);
  let loaded = false;
  box.addEventListener('toggle', async () => {
    if (!box.open || loaded) return;
    loaded = true;
    list.replaceChildren(h('p', { class: 'pix__note', text: 'Loading the pictures.' }));
    try {
      const got = await api(`/api/tasks/${encodeURIComponent(t.id)}/pictures`);
      // (2 Dec) the picture styles a picture can be drawn again in; the first choice keeps the deliverable's own
      let styles = [];
      try { styles = (await api('/api/pictures/styles')).styles || []; } catch (e) { styles = []; }
      styles = styles.filter((s) => s.id !== 'typographic');
      const rows = (got.pictures || []).map((p) => {
        const pick = h('select', { class: 'pix__style', 'aria-label': 'Picture style' },
          h('option', { value: '', text: 'Same style' }), ...styles.map((s) => h('option', { value: s.id, text: s.label, title: s.lineage })));
        pick.hidden = styles.length < 2;
        const img = p.url ? h('img', { class: 'pix__thumb', alt: '', loading: 'lazy', src: `${p.url}?v=${Date.now()}` }) : h('div', { class: 'pix__thumb' });
        const ask = h('textarea', { class: 'pix__ask', rows: 3, 'aria-label': `What slide ${p.slide}'s picture should show` });
        ask.value = p.prompt || '';
        const btn = h('button', { class: 'btn btn--quiet', type: 'button' }, 'Make it again');
        btn.addEventListener('click', async () => {
          btn.disabled = true;
          btn.textContent = 'Drawing, about a minute';
          try {
            const out = await api(`/api/tasks/${encodeURIComponent(t.id)}/pictures/${p.slide}`, { method: 'POST', json: { prompt: ask.value, world: pick.value } });
            if (img.tagName === 'IMG' && out.file) img.src = `${p.url.replace(/[^/]+$/, out.file)}?v=${Date.now()}`;
            toast(out.message || 'The picture was made again.');
            refreshTask(t.id);
          } catch (e) {
            toast((e && e.message) || 'The picture could not be made.');
          }
          btn.disabled = false;
          btn.textContent = 'Make it again';
        });
        const back = h('button', { class: 'btn btn--quiet', type: 'button', hidden: !p.can_undo }, 'Put the earlier one back');
        back.addEventListener('click', async () => {
          back.disabled = true;
          try {
            const out = await api(`/api/tasks/${encodeURIComponent(t.id)}/pictures/${p.slide}/undo`, { method: 'POST' });
            if (img.tagName === 'IMG' && out.file) img.src = `${p.url.replace(/[^/]+$/, out.file)}?v=${Date.now()}`;
            ask.value = out.prompt || ask.value;
            toast(out.message || 'The earlier picture is back.');
            refreshTask(t.id);
          } catch (e) {
            toast((e && e.message) || 'The earlier picture could not be put back.');
          }
          back.disabled = false;
        });
        btn.addEventListener('click', () => { back.hidden = false; });
        return h('div', { class: 'pix__row' }, img,
          h('div', { class: 'pix__body' }, h('p', { class: 'pix__title', text: p.label || `Slide ${p.slide}: ${p.title}` }),
            (p.defects || []).length ? h('p', { class: 'pix__flag', text: `Worth a look: ${p.defects.join('; ')}` }) : null, ask,
            h('div', { class: 'pix__acts' }, pick, btn, back)));
      });
      list.replaceChildren(...(rows.length ? rows : [h('p', { class: 'pix__note', text: 'There are no generated pictures here.' })]));
    } catch (e) {
      loaded = false;
      list.replaceChildren(h('p', { class: 'pix__note', text: 'The pictures could not be listed.' }));
    }
  });
  return box;
}

function actionsEl(t, opts) {
  const row = h('div', { class: 'task__actions' });
  const view = `/api/tasks/${encodeURIComponent(t.id)}/view`;
  if (t.status === 'done' && EXPORT_KINDS.includes(t.kind)) row.append(downloadsEl(t));
  if (t.kind === 'deck') {
    // Plan Part 7 (BR3): the same slides in the other brand, re-rendered with no model call and no cost.
    const other = ((t.brief && t.brief.brand) || 'nxt') === 'nu' ? 'nxt' : 'nu';
    const btn = h('button', { class: 'btn btn--quiet', type: 'button', title: 'Same slides and sources, re-rendered at no cost',
      onclick: async () => {
        btn.disabled = true;
        btn.textContent = `Switching to ${P.BRAND_NAMES[other]}`;
        try {
          await api(`/api/tasks/${encodeURIComponent(t.id)}/rebrand`, { method: 'POST', json: { brand: other } });
          await refreshTask(t.id);
          toast(`The deck is now in the ${P.BRAND_NAMES[other]} brand.`);
        } catch (e) {
          btn.disabled = false;
          btn.textContent = `Switch to ${P.BRAND_NAMES[other]} brand`;
          toast((e && e.message) || 'The brand could not be switched.');
        }
      } }, `Switch to ${P.BRAND_NAMES[other]} brand`);
    row.append(btn);
    if (opts.full && t.status === 'done') row.append(picturesEl(t));
  }
  // (2 Dec, owner: "the ability to regenerate all graphics later, just as they are able to in the deck") the same panel
  // for a journey map's illustrations and an illustrated infographic's
  if (opts.full && t.status === 'done' && (t.kind === 'journey_map' || t.kind === 'diagram')) row.append(picturesEl(t));
  if (!opts.full) row.append(h('button', { class: 'btn', type: 'button', onclick: () => openTask(t.id) },
    P.isEvidence(t) ? 'See all findings' : (OPEN_WORDS[t.kind] || 'Open')));
  if (['journey_map', 'deck', 'social', 'prototype', 'artifact', 'themes', 'diagram', 'datatable', 'audio_overview', 'video_transcript', 'career_doc'].includes(t.kind)) {
    row.append(h('a', { class: 'btn btn--quiet', href: view, target: '_blank', rel: 'noopener noreferrer' }, icon('external', 'ic--sm'), 'Open in a new tab'));
  }
  if (t.status === 'done' && t.kind === 'video_transcript') {
    const sid = (String(t.summary || '').match(/stored as (S\d+)/) || [])[1] || '';
    const name = String((t.brief || {}).title || 'the recording');
    if (sid) {
      row.prepend(h('button', { class: 'btn btn--accent', type: 'button', title: 'The next message you send is written from this transcript', onclick: () => {
        // attached for the next message even if it went with an earlier one (recordAttachments skips a file still waiting)
        recordAttachments([{ name: `${name} (transcript)`, source_id: sid }], t.engagement_id);
        fillComposer(`From the transcript of "${name}", `);
      } }, icon('clip', 'ic--sm'), 'Use in my next message'));
    }
    // owner 22 Nov: links to download the transcripts
    for (const [file, word] of [['transcript.txt', 'TXT'], ['transcript.md', 'Markdown'], ['transcript.srt', 'SRT'], ['transcript.vtt', 'VTT']]) {
      row.append(h('a', { class: 'btn btn--quiet', href: taskFile(t, file), download: file }, icon('download', 'ic--sm'), `Transcript (${word})`));
    }
  }
  if (t.status === 'done' && t.kind === 'social') {
    row.append(h('a', { class: 'btn btn--quiet', href: `/api/tasks/${encodeURIComponent(t.id)}/posts.csv`, download: 'reddit-posts.csv' }, icon('download', 'ic--sm'), 'Download posts (CSV)'));
  }
  if (t.status === 'done' && t.kind === 'datatable') {
    row.append(h('a', { class: 'btn btn--quiet', href: taskFile(t, 'datatable.csv'), download: 'datatable.csv' }, icon('download', 'ic--sm'), 'Download CSV'));
  }
  // 28 Nov: a resume, cover letter or portfolio downloads as Word, Markdown, text and (a resume) JSON Resume; the PDF is
  // the export button's. A review has no document, so it offers none of these.
  if (t.status === 'done' && t.kind === 'career_doc' && !['review', 'find_jobs'].includes((t.brief || {}).mode)) {
    const stem = P.careerLabel(t.brief).toLowerCase().replace(/\s+/g, '-');
    const files = [['document.docx', 'Word', 'docx'], ['document.pdf', 'PDF', 'pdf'], ['document.md', 'Markdown', 'md'], ['document.txt', 'Text', 'txt']];
    if ((t.brief || {}).kind === 'resume') {
      files.push(['resume.json', 'JSON Resume', 'json'], ['resume.tex', 'LaTeX', 'tex'], ['resume_cv.yaml', 'rendercv', 'yaml']);
    }
    for (const [file, word, ext] of files) {
      row.append(h('a', { class: 'btn btn--quiet', href: taskFile(t, file), download: `${stem}.${ext}` }, icon('download', 'ic--sm'), word));
    }
  }
  if (t.status === 'done' && t.kind === 'audio_overview' && audioReady(t)) {
    row.append(h('a', { class: 'btn btn--quiet', href: taskFile(t, 'audio.mp3'), download: 'audio-overview.mp3' }, icon('download', 'ic--sm'), 'Download the audio'));
  }
  if (t.kind === 'artifact' && t.status === 'done') {
    row.append(h('a', { class: 'btn btn--quiet', href: `/api/tasks/${encodeURIComponent(t.id)}/artifact/download` }, 'Download the HTML'));
  }
  return row;
}

function feedbackEl(t) {
  const wrap = h('div', { class: 'feedback' });
  const done = () => wrap.replaceChildren(h('span', { class: 'feedback__done' }, icon('check', 'ic--sm'), ' Thanks. Your rating is saved.'));
  if (S.rated[t.id]) { done(); return wrap; }
  const form = h('div', { class: 'feedback__form', hidden: true });
  let choice = null;
  const pick = (label, btn) => {
    choice = label;
    wrap.querySelectorAll('.feedback__btn').forEach((b) => b.setAttribute('aria-pressed', String(b === btn)));
    const input = h('input', { type: 'text', maxlength: '300', 'aria-label': 'Reason (optional)',
      placeholder: label === 'approved' ? 'What made it useful? (optional)' : 'What was wrong? (optional)' });
    const submit = async () => {
      try {
        await api(`/api/tasks/${encodeURIComponent(t.id)}/label`, { method: 'POST', json: { label: choice, reason: input.value.trim() } });
        S.rated[t.id] = choice;
        LS.set('rated', S.rated);
        done();
      } catch { toast('Could not save the rating. Try again.'); }
    };
    input.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); submit(); } });
    form.replaceChildren(input, h('button', { class: 'btn btn--teal', type: 'button', onclick: submit }, 'Save rating'));
    form.hidden = false;
    input.focus();
  };
  const up = h('button', { class: 'btn feedback__btn', type: 'button', 'aria-pressed': 'false', onclick: () => pick('approved', up) }, icon('up', 'ic--sm'), 'Useful');
  const down = h('button', { class: 'btn feedback__btn', type: 'button', 'aria-pressed': 'false', onclick: () => pick('rejected', down) }, icon('down', 'ic--sm'), 'Not right');
  wrap.append(h('span', { class: 'feedback__q', text: 'Was this useful?' }), up, down, form);
  return wrap;
}

function suggestEl(items, label, eid) {
  return h('div', { class: 'suggest' },
    label ? h('span', { class: 'suggest__label', text: label }) : null,
    items.map((s) => h('button', { class: `prompt${s.send ? ' prompt--send' : ''}`, type: 'button', title: s.text,
      onclick: () => {
        if (eid) setFocus(eid);
        closeSheet();
        if (s.send) send(s.text); else fillComposer(s.text);
      } }, s.send ? icon('send') : null, s.label)));
}

function detailsEl(summary, text) {
  return h('details', { class: 'details' }, h('summary', { text: summary }), h('pre', { text }));
}

// ---- conversation ---------------------------------------------------------------------------------
function normalizeTurn(r) {
  const rec = { reply: r.reply || '', chips: [], tasks: [], approvals: [], plans: [], media: [], found: [], work: [], changed: [], started: [], raw: '',
    trace: /^tr_[0-9a-f]{12}$/.test(r.trace_id || '') ? r.trace_id : '' };
  const listed = [];
  for (const tr of r.trace || []) {
    const out = tr.output && typeof tr.output === 'object' ? tr.output : {};
    // 29 Nov: small talk carries next steps shaped by the person's workspace, and no "used a tool" chip
    if (tr.tool === 'system_guide') {          // 30 Nov: answered from the system guide; the chapters are named in the reply
      rec.suggest = [{ label: 'Quiz me on this', text: 'Make a quiz about how IA Next Local works', send: false },
        { label: 'Explain it more simply', text: 'Explain that again as you would to a sixth grader: how do you work?', send: false }];
      continue;
    }
    if (tr.tool === 'small_talk') {
      rec.suggest = (out.suggest || []).filter((s) => s && s.label && s.text).slice(0, 3).map((s) => ({ label: String(s.label), text: String(s.text), send: !!s.send }));
      continue;
    }
    // 29 Nov (memory plan): a kept memory, something noticed, and the profile questions are cards of their own, not chips
    if ((tr.tool === 'remember' || tr.tool === 'memory_offer') && out.belief && typeof out.belief.id === 'string') {
      rec[tr.tool === 'remember' ? 'memory' : 'offer'] = { belief: out.belief, options: Array.isArray(out.options) ? out.options : [] };
      continue;
    }
    if (tr.tool === 'profile' && Array.isArray(out.questions)) {
      rec.profile = { questions: out.questions, answers: out.answers || {} };
      continue;
    }
    if (tr.tool === 'memory_ledger' && Array.isArray(out.told)) { rec.ledger = out; continue; }
    if (tr.tool === 'schedule_created') { if (out.schedule && out.schedule.id) rec.schedule = out.schedule; continue; }
    rec.chips.push(P.toolChip(tr.tool, out));
    if (typeof out.task_id === 'string' && !rec.tasks.includes(out.task_id)) rec.tasks.push(out.task_id);
    if ((tr.tool === 'task_status' || tr.tool === 'read_report') && !out.error && tr.input && typeof tr.input.task_id === 'string' && !rec.tasks.includes(tr.input.task_id)) rec.tasks.push(tr.input.task_id);
    if ((tr.tool === 'rebrand_deck' || tr.tool === 'revise_slide') && !out.error && typeof out.task_id === 'string') rec.changed.push(out.task_id);
    if (/^(start_|analyze_uploads$|retry_task$)/.test(tr.tool) && out.started && typeof out.task_id === 'string') rec.started.push(out.task_id);
    if (out.approval === 'pending' && typeof out.approval_id === 'string') rec.approvals.push(out.approval_id);
    if (out.plan === 'proposed' && typeof out.plan_id === 'string' && !rec.plans.includes(out.plan_id)) rec.plans.push(out.plan_id);
    if (isView(out.view)) rec.media.push({ kind: out.video ? 'video' : 'image', view: out.view });
    // 28 Nov (owner): the pictures and videos a web answer found come with it
    if ((tr.tool === 'web_answer' || tr.tool === 'web_search') && Array.isArray(out.media)) {
      for (const m of out.media) if (m && /^https:\/\//.test(m.src || '') && /^https?:\/\//.test(m.url || '')) rec.found.push(m);
    }
    // 29 Nov (owner): with a data pack selected, a web answer offers deep research with it in one tap
    if ((tr.tool === 'web_answer' || tr.tool === 'web_search') && Array.isArray(out.suggest) && out.suggest.length) {
      rec.suggest = out.suggest.filter((s) => s && s.label && s.text).slice(0, 3).map((s) => ({ label: String(s.label), text: String(s.text), send: !!s.send }));
    }
    // 29 Nov (owner: "make the experience of those stories more engaging, visual, and with the media accompanying them")
    if ((tr.tool === 'web_answer' || tr.tool === 'web_search') && Array.isArray(out.stories) && out.stories.length && out.head) {
      rec.stories = out.stories.filter((c) => c && /^https?:\/\//.test(c.url || '')).slice(0, 12);
      rec.videos = (out.videos || []).filter((m) => m && /^https:\/\//.test(m.src || '') && /^https?:\/\//.test(m.url || '')).slice(0, 6);
      rec.storyHead = String(out.head || '');
      rec.storyFoot = String(out.foot || '');
    }
    if (tr.tool === 'list_engagements' && Array.isArray(out.engagements)) {
      for (const e of out.engagements) for (const t of e.tasks || []) if (t && t.id && (!S.focus || e.id === S.focus)) listed.push(t);
    }
  }
  rec.work = listed.sort((a, b) => (b.created || 0) - (a.created || 0)).map((t) => t.id).filter((id) => !rec.tasks.includes(id)).slice(0, 8);
  rec.chips = rec.chips.filter((c, i, arr) => arr.findIndex((x) => x.text === c.text) === i);
  try {
    rec.raw = JSON.stringify((r.trace || []).map((tr) => ({ tool: tr.tool, input: tr.input, output: tr.output })), null, 1).slice(0, 8000);
  } catch { rec.raw = ''; }
  return rec;
}

// What IA Next keeps about the person (29 Nov, memory plan approaches 4 and 5). A kept memory shows the person's words
// and where it applies, as one segmented choice (everything, the engagement, its client, a kind of work), with Forget.
// Something IA Next noticed asks first: Keep it, with the same choice of where, or No. Nothing inferred is used before a yes.
function memoryCard(m, mode) {
  let b = m.belief;
  let opts = m.options || [];
  const card = h('div', { class: `memcard memcard--${mode}`, 'data-belief': b.id });
  const post = (path, body) => api(`/api/beliefs/${encodeURIComponent(b.id)}/${path}`, body ? { method: 'POST', json: { focus: S.focus || '', ...body } } : { method: 'POST' });
  const done = (text) => card.replaceChildren(h('p', { class: 'memcard__done', text }));
  const paint = () => {
    const seg = h('div', { class: 'seg memcard__seg', role: 'radiogroup', 'aria-label': 'Where this applies' }, opts.map((o) => h('button', {
      // nothing is chosen on something noticed until the person picks: the suggested place is outlined, not filled
      class: `seg__b${mode === 'offer' && o.current ? ' seg__b--suggested' : ''}`, type: 'button', role: 'radio',
      'aria-checked': mode === 'kept' && o.current ? 'true' : 'false', text: o.label,
      onclick: async () => {
        if (o.current && mode === 'kept') return;
        try {
          const r = mode === 'offer' ? await post('accept', { scope_kind: o.scope_kind, scope: o.scope })
            : await post('scope', { scope_kind: o.scope_kind, scope: o.scope });
          b = r.belief; opts = r.options || opts;
          if (mode === 'offer') { mode = 'kept'; card.className = 'memcard memcard--kept'; }
          card.dataset.belief = b.id;
          paint();
          toast(`Kept, for ${b.scope_kind === 'always' ? 'everything' : b.scope_label}`);
        } catch { toast('That could not be changed. Try again.'); }
      } })));
    const head = h('div', { class: 'memcard__head' },
      h('span', { class: 'memcard__k', text: mode === 'offer' ? 'Noticed' : 'Kept in memory' }),
      mode === 'offer' && b.evidence ? h('span', { class: 'memcard__why', text: b.evidence }) : null);
    const actions = mode === 'offer'
      ? h('div', { class: 'memcard__acts' },
        h('span', { class: 'memcard__ask', text: 'Keep it for' }), seg,
        h('button', { class: 'btn btn--quiet memcard__no', type: 'button', text: 'No', onclick: async () => {
          try { await post('decline'); done('Not kept. I will not suggest it again.'); } catch { toast('That could not be saved. Try again.'); }
        } }))
      : h('div', { class: 'memcard__acts' },
        h('span', { class: 'memcard__ask', text: 'Applies to' }), seg,
        h('button', { class: 'btn btn--quiet memcard__no', type: 'button', text: 'Forget', onclick: async () => {
          try { await post('forget'); done('Forgotten. It is gone from memory and will not come back.'); } catch { toast('That could not be forgotten. Try again.'); }
        } }));
    card.replaceChildren(head, h('p', { class: 'memcard__claim', text: b.claim }), actions);
  };
  paint();
  return card;
}

// "What do you remember about me?" (29 Nov, memory plan approach 8): the setting (Personal, Light, Off; and the
// engagement's own), then what the person told IA Next, what it noticed and waits on a yes for, and what the workspace
// holds. Rows are one line; a row opens to change where it applies, edit its words or forget it. Compare is opt-in:
// the newest question answered with and without personal memory, blind, and the person picks.
function ledgerCard(led, opts = {}) {
  const card = h('div', { class: `ledger${opts.panel ? ' ledger--panel' : ''}` });
  const beliefPost = (id, path, json) => api(`/api/beliefs/${encodeURIComponent(id)}/${path}`, json ? { method: 'POST', json: { focus: S.focus || '', ...json } } : { method: 'POST' });
  const modeSeg = (value, choices, onPick) => h('div', { class: 'seg memcard__seg', role: 'radiogroup' }, choices.map(([v, label]) => h('button', {
    class: 'seg__b', type: 'button', role: 'radio', 'aria-checked': v === value ? 'true' : 'false', text: label,
    onclick: async (e) => {
      if (v === value) return;
      try {
        await onPick(v);
        value = v;
        e.target.parentElement.querySelectorAll('.seg__b').forEach((b) => b.setAttribute('aria-checked', b === e.target ? 'true' : 'false'));
      } catch { toast('That could not be changed. Try again.'); }
    } })));
  const words = h('p', { class: 'ledger__words', text: (led.mode_words || {})[led.mode] || '' });
  const head = h('div', { class: 'ledger__set' },
    h('span', { class: 'ledger__k', text: 'Personalization' }),
    modeSeg(led.mode, [['personal', 'Personal'], ['light', 'Light'], ['off', 'Off']], async (v) => {
      await api('/api/personalization', { method: 'POST', json: { mode: v } });
      setText(words, (led.mode_words || {})[v] || '');
      toast(`Personalization: ${v}`);
    }));
  const parts = [opts.panel ? null : h('div', { class: 'memcard__head' }, h('span', { class: 'memcard__k', text: 'What I remember' })), head, words].filter(Boolean);
  if (led.engagement) {
    parts.push(h('div', { class: 'ledger__set' }, h('span', { class: 'ledger__k', text: `In ${led.engagement.title}` }),
      modeSeg(led.engagement.mode || '', [['', 'Same as you'], ['light', 'Light'], ['off', 'Off']], async (v) => {
        await api('/api/personalization', { method: 'POST', json: { mode: v, engagement_id: led.engagement.id } });
        toast(v ? `Personalization in this engagement: ${v}` : 'This engagement follows your setting');
      })));
  }
  const row = (b) => {
    let opts = b.options || [];
    const claim = h('span', { class: 'ledger__claim', text: b.claim });
    const where = h('span', { class: 'ledger__where', text: b.scope_kind === 'always' ? 'everything' : b.scope_label });
    const body = h('div', { class: 'ledger__body' });
    const d = h('details', { class: 'ledger__row' }, h('summary', null, claim, where), body);
    const paint = () => {
      const seg = h('div', { class: 'seg memcard__seg', role: 'radiogroup', 'aria-label': 'Where this applies' }, opts.map((o) => h('button', {
        class: 'seg__b', type: 'button', role: 'radio', 'aria-checked': o.current ? 'true' : 'false', text: o.label,
        onclick: async () => {
          if (o.current) return;
          try {
            const r = await beliefPost(b.id, 'scope', { scope_kind: o.scope_kind, scope: o.scope });
            b = { ...b, ...r.belief }; opts = r.options || opts;
            setText(where, b.scope_kind === 'always' ? 'everything' : b.scope_label);
            paint();
          } catch { toast('That could not be changed. Try again.'); }
        } })));
      const edit = h('button', { class: 'btn btn--quiet', type: 'button', text: 'Edit', onclick: () => {
        const ta = h('textarea', { class: 'profile__in', rows: 2, maxlength: 400 });
        ta.value = b.claim;
        body.replaceChildren(ta, h('div', { class: 'memcard__acts' },
          h('button', { class: 'btn btn--accent', type: 'button', text: 'Save', onclick: async () => {
            const v = ta.value.trim();
            if (!v || v === b.claim) { paint(); return; }
            try { const r = await beliefPost(b.id, 'edit', { claim: v }); b = { ...b, ...r.belief }; opts = r.options || opts; setText(claim, b.claim); paint(); }
            catch { toast('That could not be saved. Try again.'); }
          } }),
          h('button', { class: 'btn btn--quiet', type: 'button', text: 'Cancel', onclick: paint })));
        ta.focus();
      } });
      const forget = h('button', { class: 'btn btn--quiet memcard__no', type: 'button', text: 'Forget', onclick: async () => {
        try { await beliefPost(b.id, 'forget'); d.replaceWith(h('p', { class: 'memcard__done', text: 'Forgotten. It will not come back.' })); }
        catch { toast('That could not be forgotten. Try again.'); }
      } });
      body.replaceChildren(h('div', { class: 'memcard__acts' }, h('span', { class: 'memcard__ask', text: 'Applies to' }), seg), h('div', { class: 'memcard__acts' }, edit, forget));
    };
    paint();
    return d;
  };
  const noticed = (b) => {
    const el = h('div', { class: 'ledger__noticed' },
      h('div', { class: 'ledger__ntext' }, h('span', { class: 'ledger__claim', text: b.claim }), b.evidence ? h('span', { class: 'ledger__why', text: b.evidence }) : null),
      h('div', { class: 'ledger__nacts' },
        h('button', { class: 'btn btn--quiet', type: 'button', text: 'Keep', onclick: async () => {
          try { await beliefPost(b.id, 'accept'); el.replaceWith(h('p', { class: 'memcard__done', text: `Kept: ${b.claim}` })); } catch { toast('That could not be saved. Try again.'); }
        } }),
        h('button', { class: 'btn btn--quiet', type: 'button', text: 'No', onclick: async () => {
          try { await beliefPost(b.id, 'decline'); el.replaceWith(h('p', { class: 'memcard__done', text: 'Not kept. I will not suggest it again.' })); } catch { toast('That could not be saved. Try again.'); }
        } })));
    return el;
  };
  parts.push(h('h4', { class: 'ledger__h', text: 'You told me' }),
    (led.told || []).length ? h('div', { class: 'ledger__rows' }, led.told.map(row))
      : h('p', { class: 'ledger__empty', text: 'Nothing yet. Say "remember that ..." or "get to know me".' }));
  if ((led.noticed || []).length) parts.push(h('h4', { class: 'ledger__h', text: 'Noticed, waiting on your yes' }), h('div', { class: 'ledger__rows' }, led.noticed.map(noticed)));
  // (step 4, change detection) what may no longer hold is not used until the person says it still does
  const stale = (b) => {
    const el = h('div', { class: 'ledger__noticed' },
      h('div', { class: 'ledger__ntext' }, h('span', { class: 'ledger__claim', text: b.claim }), b.stale_reason ? h('span', { class: 'ledger__why', text: b.stale_reason }) : null),
      h('div', { class: 'ledger__nacts' },
        h('button', { class: 'btn btn--quiet', type: 'button', text: 'Still right', onclick: async () => {
          try { await beliefPost(b.id, 'keep'); el.replaceWith(h('p', { class: 'memcard__done', text: `Used again: ${b.claim}` })); } catch { toast('That could not be saved. Try again.'); }
        } }),
        h('button', { class: 'btn btn--quiet', type: 'button', text: 'Forget', onclick: async () => {
          try { await beliefPost(b.id, 'forget'); el.replaceWith(h('p', { class: 'memcard__done', text: 'Forgotten. It will not come back.' })); } catch { toast('That could not be forgotten. Try again.'); }
        } })));
    return el;
  };
  if ((led.stale || []).length) parts.push(h('h4', { class: 'ledger__h', text: 'May be out of date' }), h('div', { class: 'ledger__rows' }, led.stale.map(stale)));
  if ((led.workspace || []).length) {
    parts.push(h('details', { class: 'ledger__ws' }, h('summary', { text: 'From your workspace' }),
      h('dl', { class: 'ledger__dl' }, led.workspace.flatMap((f) => [h('dt', { text: f.label }), h('dd', { text: f.text })]))));
  }
  // opt-in blind pairs
  const tally = (t) => (t && t.picked ? `You preferred the answer that used your memory ${t.personal_won} of ${t.picked} time${t.picked === 1 ? '' : 's'}.` : '');
  const cmpLine = h('p', { class: 'ledger__words', text: tally(led.pairs) });
  const cmpBox = h('div', { class: 'ledger__cmp' });
  const cmpBtn = h('button', { class: 'btn btn--quiet', type: 'button', text: 'Compare on my last question', onclick: async () => {
    cmpBtn.disabled = true;
    cmpBox.replaceChildren(h('p', { class: 'ledger__words', text: 'Writing two answers on this machine, one with your memory and one without.' }));
    try {
      const r = await api('/api/personalization/compare', { method: 'POST', json: { conversation_id: S.conv || '', focus: S.focus || '' } });
      const pickBtn = (k) => h('button', { class: 'btn btn--quiet', type: 'button', text: 'This one reads better', onclick: async () => {
        try {
          const res = await api(`/api/personalization/pairs/${encodeURIComponent(r.id)}`, { method: 'POST', json: { pick: k } });
          cmpBox.querySelectorAll('.ledger__ans').forEach((el) => {
            const mine = el.dataset.k === res.personal;
            el.classList.toggle('ledger__ans--picked', el.dataset.k === k);
            el.querySelector('.ledger__ansk').textContent = mine ? 'Used your memory' : 'Without memory';
            el.querySelector('button')?.remove();
          });
          setText(cmpLine, tally(res.tally));
        } catch { toast('That could not be saved. Try again.'); }
      } });
      cmpBox.replaceChildren(h('p', { class: 'ledger__q', text: r.question }), h('div', { class: 'ledger__pair' },
        ['a', 'b'].map((k) => h('div', { class: 'ledger__ans', 'data-k': k }, h('span', { class: 'ledger__ansk', text: k.toUpperCase() }), h('p', { text: r[k] }), pickBtn(k)))));
    } catch (e) {
      cmpBox.replaceChildren(h('p', { class: 'ledger__words', text: (e && e.message) || 'That could not be compared. Try again.' }));
    } finally { cmpBtn.disabled = false; }
  } });
  parts.push(h('details', { class: 'ledger__ws' }, h('summary', { text: 'Does memory help? Compare blind' }),
    h('p', { class: 'ledger__words', text: 'Two answers to your newest question, one with your memory and one without, in a random order. Pick the one that reads better; I tell you which was which.' }),
    cmpBtn, cmpBox, cmpLine));
  card.replaceChildren(...parts);
  return card;
}

// "Get to know me" (29 Nov, approach 5): five short questions, any of them; each answer is kept in the person's words.
function profileCard(p) {
  const fields = (p.questions || []).map((q) => {
    const input = h('textarea', { class: 'profile__in', rows: 1, maxlength: 400, placeholder: q.hint || '', 'aria-label': q.ask });
    input.value = (p.answers || {})[q.key] || '';
    const grow = () => { input.style.height = 'auto'; input.style.height = `${Math.min(input.scrollHeight, 140)}px`; };
    input.addEventListener('input', grow);
    requestAnimationFrame(grow);
    return { q, input, el: h('label', { class: 'profile__row' }, h('span', { class: 'profile__q', text: q.ask }), input) };
  });
  const status = h('span', { class: 'profile__status', role: 'status' });
  const card = h('form', { class: 'profile', onsubmit: async (e) => {
    e.preventDefault();
    const answers = Object.fromEntries(fields.map((f) => [f.q.key, f.input.value.trim()]).filter(([, v]) => v));
    if (!Object.keys(answers).length) { setText(status, 'Answer at least one, or leave it for later.'); return; }
    try {
      const r = await api('/api/profile', { method: 'POST', json: { answers } });
      setText(status, `Kept ${plural((r.kept || []).length, 'answer')}, in your words. Change any of them here, any time.`);
    } catch { setText(status, 'That could not be saved. Try again.'); }
  } },
  h('div', { class: 'profile__rows' }, fields.map((f) => f.el)),
  h('div', { class: 'profile__foot' }, h('button', { class: 'btn btn--accent', type: 'submit', text: 'Keep these' }), status));
  return card;
}

// The pictures and videos found with a web answer (28 Nov, owner): each links to its page; a YouTube video can be sent
// to the transcriber, which asks first on its own plan card. Pictures load with no referrer, straight from their hosts.
function foundEl(items) {
  const yt = (u) => /(?:youtube\.com\/watch|youtu\.be\/|youtube\.com\/shorts\/)/.test(u || '');
  return h('div', { class: 'found', 'aria-label': 'Pictures and videos found' }, items.slice(0, 18).map((m) => {
    const fig = h('figure', { class: `found__item found__item--${m.type === 'video' ? 'video' : 'image'}` },
      h('a', { href: m.url, target: '_blank', rel: 'noopener noreferrer', title: m.title || m.publisher || '' },
        h('img', { src: m.src, alt: m.title || '', loading: 'lazy', referrerpolicy: 'no-referrer',
          onerror: (e) => { const f = e.target.closest('figure'); if (f) f.remove(); } }),
        m.type === 'video' ? h('span', { class: 'found__play', 'aria-hidden': 'true', text: '▶' }) : null,
        m.duration ? h('span', { class: 'found__time', text: m.duration }) : null),
      h('figcaption', {}, h('span', { class: 'found__title', text: m.title || m.publisher || '' }),
        h('span', { class: 'found__src', text: m.publisher || '' })));
    if (m.type === 'video' && yt(m.url)) {
      fig.append(h('button', { class: 'btn btn--quiet found__go', type: 'button', title: 'Transcribe this video (its plan card asks first)',
        onclick: () => send(`Transcribe ${m.url}`) }, 'Transcribe'));
    }
    return fig;
  }));
}

// Today's stories as cards (29 Nov, owner: "make the experience of those stories more engaging, visual, and with the
// media accompanying them"). The person's own stories first (close to an engagement or a recent search, said on the card),
// then a lead story with its picture large, then the rest; the videos found; the sources line; the text one tap away.
function storiesEl(rec) {
  const mono = (name) => (String(name || '?').replace(/^(the|www\.)\s*/i, '').match(/[A-Za-z0-9]/) || ['?'])[0].toUpperCase();
  const card = (c, i, kind) => {
    const pic = h('a', { class: `story__pic${c.picture ? '' : ' story__pic--none'}`, href: c.url, target: '_blank', rel: 'noopener noreferrer',
      tabindex: '-1', 'aria-hidden': 'true' },
      c.picture ? h('img', { src: c.picture, alt: '', loading: 'lazy', referrerpolicy: 'no-referrer',
        onerror: (e) => { const s = e.target.closest('.story'); if (s) s.classList.add('story--nopic'); } })
        : null);
    const meta = h('p', { class: 'story__meta' },
      h('span', { class: 'story__src', text: c.publisher || 'web' }),
      c.when ? h('span', { class: 'story__when', text: c.when }) : null,
      ...(c.also || []).filter((a) => a.publisher && /^https?:\/\//.test(a.url || ''))
        .map((a) => h('a', { class: 'story__also', href: a.url, target: '_blank', rel: 'noopener noreferrer', text: `also ${a.publisher}` })));
    return h('article', { class: `story story--${kind}`, style: `--i:${i}` }, pic,
      h('div', { class: 'story__body' },
        c.for_you ? h('p', { class: 'story__why', title: 'Close by meaning to your work' }, icon('spark', 'ic--sm'), h('span', { text: c.for_you.label })) : null,
        h('h4', { class: 'story__title' }, h('a', { href: c.url, target: '_blank', rel: 'noopener noreferrer', text: c.title || c.text })),
        c.text && c.text !== c.title ? h('p', { class: 'story__text', text: c.text }) : null,
        meta));
  };
  // a story without a picture is a compact row with its outlet's initial, never a large empty tile
  const row = (c, i) => h('article', { class: 'story story--row', style: `--i:${i}` },
    h('span', { class: 'story__badge', 'aria-hidden': 'true', text: mono(c.publisher) }),
    h('div', { class: 'story__body' },
      c.for_you ? h('p', { class: 'story__why', title: 'Close by meaning to your work' }, icon('spark', 'ic--sm'), h('span', { text: c.for_you.label })) : null,
      h('h4', { class: 'story__title' }, h('a', { href: c.url, target: '_blank', rel: 'noopener noreferrer', text: c.title || c.text })),
      c.text && c.text !== c.title ? h('p', { class: 'story__text', text: c.text }) : null,
      h('p', { class: 'story__meta' }, h('span', { class: 'story__src', text: c.publisher || 'web' }), c.when ? h('span', { class: 'story__when', text: c.when }) : null)));
  let n = 0;
  const block = (list, withLead) => {
    const pics = list.filter((c) => c.picture);
    const rows = list.filter((c) => !c.picture);
    const lead = withLead ? pics.shift() : null;
    return [lead ? card(lead, n++, 'lead') : null,
      pics.length ? h('div', { class: 'stories__grid' }, pics.map((c) => card(c, n++, 'card'))) : null,
      rows.length ? h('div', { class: 'stories__rows' }, withLead && (lead || pics.length) ? h('p', { class: 'stories__label stories__label--quiet', text: 'More stories' }) : null,
        rows.map((c) => row(c, n++))) : null];
  };
  const mine = rec.stories.filter((c) => c.for_you);
  const rest = rec.stories.filter((c) => !c.for_you);
  return h('section', { class: 'stories', 'aria-label': rec.storyHead || 'Stories' },
    h('h3', { class: 'stories__head', text: rec.storyHead }),
    mine.length ? h('div', { class: 'stories__group' },
      h('p', { class: 'stories__label' }, icon('spark', 'ic--sm'), 'For you'), ...block(mine, false)) : null,
    ...block(rest, true),
    (rec.videos || []).length ? h('div', { class: 'stories__group' },
      h('p', { class: 'stories__label' }, icon('play', 'ic--sm'), 'Video'), foundEl(rec.videos)) : null,
    rec.storyFoot ? h('div', { class: 'md stories__foot', md: P.scrubIds(rec.storyFoot) }) : null,
    rec.reply ? h('details', { class: 'stories__text' }, h('summary', { text: 'Read as a list' }), h('div', { class: 'md', md: P.scrubIds(rec.reply) })) : null);
}

function agentEl(item) {
  const rec = item.rec;
  const body = h('div', { class: 'msg__body' });
  if (rec.chips.length) body.append(h('div', { class: 'chips', 'aria-label': 'What I did' }, rec.chips.map((c) => h('span', { class: `chip chip--${c.tone}`, text: c.text }))));
  const storyView = (rec.stories || []).length > 0;
  if (storyView) body.append(storiesEl(rec));                  // the stories as cards; the same text is one tap away
  else if (rec.reply) body.append(h('div', { class: 'md', md: P.scrubIds(rec.reply) }));
  if (rec.media.length) {
    body.append(h('div', { class: 'media' }, rec.media.map((m) => (m.kind === 'video'
      ? h('video', { src: m.view, controls: true, preload: 'metadata', playsinline: true })
      : h('img', { src: m.view, alt: 'Image made for this engagement', loading: 'lazy' })))));
  }
  if ((rec.found || []).length && !storyView) body.append(foundEl(rec.found));
  if (rec.memory) body.append(memoryCard(rec.memory, 'kept'));
  if (rec.offer) body.append(memoryCard(rec.offer, 'offer'));
  if (rec.profile) body.append(profileCard(rec.profile));
  if (rec.ledger) body.append(ledgerCard(rec.ledger));
  if (rec.schedule) body.append(scheduleCard(rec.schedule));
  for (const aid of rec.approvals) body.append(approvalSlot(aid));
  for (const pid of rec.plans || []) body.append(planCard(pid));
  if (!S.focus && (rec.plans || []).length && !rec._focused) {       // "New engagement" became a real one (E9)
    rec._focused = true;
    api(`/api/plans/${encodeURIComponent(rec.plans[0])}`).then(async (pl) => {
      if (!pl || !pl.engagement_id || S.focus) return;
      if (!S.engById.has(pl.engagement_id)) await refreshEngagements();
      if (S.engById.has(pl.engagement_id)) setFocus(pl.engagement_id);
    }).catch(() => { /* the card still shows where it is filed */ });
  }
  for (const tid of rec.tasks) body.append(taskCard(tid, { ask: item.ask }));
  if (rec.work.length) body.append(h('div', { class: 'workgrid workgrid--inline' }, rec.work.map((id) => workCard({ type: 'task', key: id }))));
  const stepsNode = item.steps && item.steps.branches && item.steps.branches.length ? turnSteps(item.steps) : null;
  const rawEl = rec.raw && rec.raw !== '[]' ? detailsEl('Details', rec.raw) : null;
  if (rec.trace) body.append(turnProcessEl(rec.trace, stepsNode, rawEl ? [rawEl] : []));   // 28 Nov: one panel per reply
  else {
    if (stepsNode) body.append(h('details', { class: 'turnsteps' }, h('summary', { text: 'Steps' }), stepsNode));
    if (rawEl) body.append(rawEl);
  }
  return h('div', { class: 'msg msg--agent' }, h('div', { class: 'msg__avatar' }, presenceEl({ still: true })), body);
}

function approvalSlot(aid) {
  const slot = h('div');
  const a = S.approvals.find((x) => x.id === aid);
  if (a) slot.append(approvalCard(a));
  else {
    api('/api/approvals').then((r) => {
      const row = (r.pending || []).find((x) => x.id === aid);
      if (row) slot.append(approvalCard(row));
    }).catch(() => {});
  }
  return slot;
}

function errorEl(item) {
  const msg = item.status === 0
    ? 'I could not reach the IA Next service. Check that it is running, then try again.'
    : item.status === 400 ? 'That message could not be sent. Change it and try again.'
      : 'I could not answer that. The model service returned an error.';
  return h('div', { class: 'msg msg--agent' }, h('div', { class: 'msg__avatar' }, presenceEl({ still: true })),
    h('div', { class: 'msg__body' }, h('div', { class: 'errline' },
      h('p', { text: msg }),
      h('div', { class: 'task__actions' }, h('button', { class: 'btn btn--warn', type: 'button', onclick: () => send(item.ask) }, icon('retry', 'ic--sm'), 'Try again')),
      detailsEl('Details', item.detail || ''))));
}

function itemEl(item) {
  if (item.type === 'user') return h('div', { class: 'msg msg--user', text: item.text });
  if (item.type === 'agent') return agentEl(item);
  if (item.type === 'error') return errorEl(item);
  if (item.type === 'files') return filesEl(item);
  if (item.type === 'recordings') return recordingsEl(item);
  return h('div');
}

// Attached recordings, as a request and its answer: what was attached, one card per recording with its steps (who is
// working, on what, for how long), and a line that says when each transcript is ready. A ready transcript joins the
// files of the conversation, so the next message is written from it (QA 25 Nov, E15).
function recordingsEl(item) {
  const files = item.files || [];
  const many = files.length > 1;
  const status = h('p', { class: 'recordings__status', role: 'status' });
  const cards = files.map((f) => taskCard(f.task_id));
  const state = new Map();
  const say = () => {
    const done = files.filter((f) => state.get(f.task_id) === 'done').length;
    const failed = files.filter((f) => ['failed', 'stopped'].includes(state.get(f.task_id))).length;
    const left = files.length - done - failed;
    status.classList.toggle('recordings__status--ready', !left && done > 0);
    setText(status, left
      ? `Whisper large-v3 is transcribing ${many ? `${files.length} recordings, one after another` : 'it'} on this machine. ${done ? `${plural(done, 'transcript')} ready so far. ` : ''}Each card shows who is working and how far it is.`
      : done ? `${many ? `${plural(done, 'transcript')} are` : 'The transcript is'} ready${failed ? ` (${failed} could not be transcribed)` : ''}. ${many ? 'They are' : 'It is'} attached to this conversation: ask about ${many ? 'them' : 'it'}, or say what to make from ${many ? 'them' : 'it'}.`
        : 'The recording could not be transcribed. Its card says why.');
  };
  const el = h('div', { class: 'recordings', 'data-recordings': item.id },
    h('div', { class: 'msg msg--user', text: `Attached to transcribe: ${files.map((f) => f.name).join(', ')}` }),
    h('div', { class: 'msg msg--agent' }, h('div', { class: 'msg__avatar' }, presenceEl({ still: true })),
      h('div', { class: 'msg__body' }, status, ...cards)));
  for (const f of files) {
    watch(f.task_id, status, (t) => {
      const was = state.get(f.task_id);
      state.set(f.task_id, t.status);
      say();
      if (t.status === 'done' && !f.ready) {
        f.ready = true;
        const sid = (String(t.summary || '').match(/stored as (S\d+)/) || [])[1] || '';
        f.source_id = sid;
        saveConversation();
        // only a transcript that finished while the page was open announces itself; a reopened conversation stays quiet
        if (was && was !== 'done') {
          toast(`Transcript ready: ${f.name}`);
          if (sid && !conversationFiles().some((x) => x.source_id === sid && x.engagement_id === t.engagement_id)) {
            recordAttachments([{ name: `${f.name} (transcript)`, source_id: sid }], t.engagement_id);
          }
          setDockSuggest(P.nextAfterTask(t));
        }
      }
    });
  }
  say();
  return el;
}

function renderThread() {
  $('#thread').replaceChildren(...S.items.map(itemEl));
  paintAttached();                                 // files attached and not yet sent come back in the message box
  showView();
  scrollToEnd(false);
  const last = [...S.items].reverse().find((i) => i.type === 'agent');
  setDockSuggest(last ? P.nextAfterReply(last.rec, last.ask) : []);
}

function pushItem(item) {
  S.items.push(item);
  saveConversation();
  showView();
  $('#thread').append(itemEl(item));
  scrollToEnd(true);
}

function scrollToEnd(smooth) {
  const sc = $('#scroll');
  requestAnimationFrame(() => sc.scrollTo({ top: sc.scrollHeight, behavior: smooth ? 'smooth' : 'auto' }));
}

function setDockSuggest(items) {
  const box = $('#dockSuggest');
  if (!items.length) { box.hidden = true; box.replaceChildren(); return; }
  box.hidden = false;
  box.replaceChildren(...items.map((s) => h('button', { class: `prompt${s.send ? ' prompt--send' : ''}`, type: 'button', title: s.text,
    onclick: () => (s.send ? send(s.text) : fillComposer(s.text)) }, s.send ? icon('send') : null, s.label)));
}

async function ensureConv() {
  if (!S.conv) {
    const r = await api('/api/conversations', { method: 'POST' });
    S.conv = r.id;
    saveConversation();
  }
  return S.conv;
}

let thinkTimer = null;
function showThinking() {
  const scene = turnScene();
  S.scene = scene;
  const word = h('span', { class: 'thinking__word', text: scene.caption() });
  const time = h('span', { class: 'thinking__time mono', text: '0 s', 'aria-hidden': 'true' });
  const live = h('div', { class: 'live' });
  const el = h('div', { class: 'msg msg--agent', id: 'thinking' },
    h('div', { class: 'msg__avatar' }),
    h('div', { class: 'msg__body' }, scene.el, h('div', { class: 'thinking thinking--scene' }, h('span', { role: 'status' }, word), time), live));
  $('#thread').append(el);
  scrollToEnd(true);
  S.liveBox = live;
  const t0 = Date.now();
  thinkTimer = setInterval(() => {
    const s = (Date.now() - t0) / 1000;
    time.textContent = P.duration(s);
    const say = scene.caption();
    if (word.textContent !== say) word.textContent = say;
  }, 1000);
}

// streaming chat answers (26 Nov): the reply shows as the model writes it; the checked reply replaces it on arrival
let liveSeen = '';
async function showLiveText() {
  if (!S.conv || !S.busy) return;
  let d;
  try { d = await api(`/api/conversations/${encodeURIComponent(S.conv)}/live`); } catch { return; }
  const text = (d && d.text) || '';
  const box = $('#thinking');
  if (!box || !text || text === liveSeen) return;
  const sc = $('#scroll');
  const near = sc.scrollHeight - sc.scrollTop - sc.clientHeight < 160;
  liveSeen = text;
  let el = box.querySelector('.live__text');
  if (!el) {
    el = h('div', { class: 'msg__text live__text' });
    const body = box.querySelector('.msg__body');
    body.append(el);                                                       // the steps stay above the words (26 Nov)
  }
  el.innerHTML = renderMarkdown(text);                                    // escaped by the renderer
  if (near) scrollToEnd();
}

function hideThinking() {
  clearInterval(thinkTimer);
  S.liveBox = null;
  S.scene = null;
  const el = $('#thinking');
  if (el) el.remove();
}

async function send(text, opts = {}) {
  text = String(text || '').trim();
  if (!text || S.busy) return;
  const open = slotRanges(text);
  if (open.length && $('#input').value.trim() === text && S.slotWarned !== text) {
    const [s, e] = open[0];
    S.slotWarned = text;                     // a second Enter on the same text sends it as written
    toast(`${text.slice(s, e)} is still the example's placeholder. Type over it, or press Enter again to send as is.`);
    $('#input').focus();
    $('#input').setSelectionRange(s, e);
    return;
  }
  S.slotWarned = null;
  if (opts.focus) setFocus(opts.focus);
  const input = $('#input');
  if (input.value.trim() === text) { input.value = ''; autosize(); updateCoach(); }
  setDockSuggest([]);
  S.busy = true;
  updateSendState();
  updatePresence();
  pushItem({ type: 'user', text });
  showThinking();
  const fast = setInterval(pollEvents, 700);
  liveSeen = '';
  const liveTimer = setInterval(showLiveText, 700);
  // the files waiting in the message box go with this message: their chips clear now and their line joins the
  // conversation; if the message fails they are put back, so "Try again" still carries them
  const files = conversationFiles();
  const sent = files.filter((f) => f.fresh);
  const attachments = files.map((f) => ({ engagement_id: f.engagement_id, source_id: f.source_id, fresh: !!f.fresh }));
  sent.forEach((f) => { f.fresh = false; });
  if (sent.length) { showSentFiles(); paintAttached(); }
  try {
    await ensureConv();
    const body = { text };
    if (S.focus) body.engagement_id = S.focus;
    if (S.notes && S.notes.length) body.notes = S.notes.slice();
    if (attachments.length) body.attachments = attachments;
    const picked = sourceSelection();                         // the Sources panel's checked sources (Part 6 C2)
    if (picked && picked.engagement_id === S.focus) body.selected_sources = picked;
    const packs = selectedPacks();                            // the data packs the person chose for research
    if (packs.length) body.packs = packs;
    if (S.web) body.web = true;                               // the Web search toggle (27 Nov)
    const r = await api(`/api/conversations/${encodeURIComponent(S.conv)}/messages`, { method: 'POST', json: body });
    if (body.notes) { S.notes = []; LS.del('notes'); }   // the agent has them now
    if (sent.length) saveConversation();                 // sent with this message
    document.querySelectorAll('#attachments .att--done:not(.att--picked)').forEach((c) => c.remove());
    syncAttachments();
    const rec = normalizeTurn(r);
    rec.changed.forEach(refreshTask);      // cards already on the page show the re-rendered deck, not the cached one
    try { await pollEvents(); } catch { /* the last steps may arrive after the reply */ }
    const steps = S.scene && S.scene.snapshot ? S.scene.snapshot() : null;
    hideThinking();
    pushItem({ type: 'agent', rec, ask: text, usd: Number(r.usd) || 0, steps });
    setDockSuggest((rec.suggest || []).length ? rec.suggest : P.nextAfterReply(rec, text));
    if (rec.media.length) loadMedia(S.engs.slice(0, 12).map((e) => e.id));
  } catch (e) {
    hideThinking();
    if (sent.length) {                                    // not sent: back in the message box for the next try
      sent.forEach((f) => { f.fresh = true; });
      for (const it of S.items.filter((i) => i.type === 'files' && i.id && (i.files || []).some((f) => sent.includes(f)))) {
        const el = document.querySelector(`[data-files="${CSS.escape(it.id)}"]`);
        if (el) el.replaceWith(filesEl(it));
      }
      saveConversation();
      paintAttached();
    }
    pushItem({ type: 'error', ask: text, status: e.status ?? 0, detail: e.message });
  } finally {
    clearInterval(fast);
    clearInterval(liveTimer);
    S.busy = false;
    updateSendState();
    updatePresence();
    refreshAll();
  }
}

// ---- composer ------------------------------------------------------------------------------------
function autosize() {
  const t = $('#input');
  t.style.height = 'auto';
  t.style.height = `${Math.min(t.scrollHeight, 220)}px`;
  t.style.overflowY = t.scrollHeight > 220 ? 'auto' : 'hidden';
  updateSendState();
}

function updateSendState() {
  $('#sendBtn').disabled = S.busy || !$('#input').value.trim();
}

// Request templates carry [slots] (catalog.js). The first is selected when a template lands in the box, Tab and
// Shift and Tab move between them, and a message is not sent while one the template put there is still unfilled.
const SLOT = /\[[^\]\n]{1,48}\]/g;
const slots = new Set();

function slotRanges(value) {
  const out = [];
  for (const m of value.matchAll(SLOT)) if (slots.has(m[0])) out.push([m.index, m.index + m[0].length]);
  return out;
}

function selectSlot(back = false) {
  const t = $('#input');
  const ranges = slotRanges(t.value);
  if (!ranges.length) return false;
  const at = back ? t.selectionStart : t.selectionEnd;
  const r = back ? ([...ranges].reverse().find(([s]) => s < at) || ranges[ranges.length - 1])
    : (ranges.find(([s]) => s >= at) || ranges[0]);
  t.focus();
  t.setSelectionRange(r[0], r[1]);
  return true;
}

function fillComposer(text) {
  const t = $('#input');
  t.value = text;
  for (const m of text.matchAll(SLOT)) slots.add(m[0]);
  autosize();
  t.focus();
  t.setSelectionRange(0, 0);
  if (!selectSlot()) t.setSelectionRange(text.length, text.length);
  updateCoach();
  const c = $('#composer');
  c.classList.remove('is-filled');
  void c.offsetWidth;
  c.classList.add('is-filled');
}

// Coaching while typing: once a request asks for an output, say what it asks for and offer the parts it lacks.
function updateCoach() {
  const box = $('#coach');
  const open = slotRanges($('#input').value);
  if (open.length) {                               // a template is still being filled in: name what is left
    const v = $('#input').value;
    box.replaceChildren(...[h('span', { class: 'kicker', text: 'Type over' }),
      ...open.map(([s, e]) => h('button', { class: 'coach__slot', type: 'button', title: 'Select it to type over it',
        onclick: () => { const t2 = $('#input'); t2.focus(); t2.setSelectionRange(s, e); } }, v.slice(s, e))),
      KEYBOARD ? h('span', { class: 'coach__hint', text: 'Tab moves between them' }) : null].filter(Boolean));
    box.hidden = false;
    return;
  }
  const c = coach($('#input').value);
  if (!c) { box.hidden = true; box.replaceChildren(); return; }
  const add = (label, slot, hint) => h('button', { class: 'coach__add', type: 'button', title: hint, onclick: () => {
    const t = $('#input');
    t.value = `${t.value.replace(/[\s.?!]+$/, '')} ${slot}`;
    slots.add(slot.match(SLOT)[0]);
    autosize();
    updateCoach();
    t.setSelectionRange(t.value.length, t.value.length);
    selectSlot(true);
  } }, icon('plus', 'ic--sm'), label);
  const have = (label) => h('span', { class: 'coach__have' }, icon('check', 'ic--sm'), label);
  const scoped = S.focus && S.engById.get(S.focus);
  const packs = selectedPacks().length;
  box.replaceChildren(...[                        // replaceChildren writes a null as the text "null": parts that do not apply are dropped
    h('span', { class: 'coach__what' }, h('span', { class: 'kicker', text: 'Asking for' }), ` ${c.what}`),
    c.wantsAudience ? (c.audience ? have('Audience') : add('Audience', 'for [audience]', 'Add who it is for: a role, a team or a person')) : null,
    c.data ? have('Data') : packs ? have(plural(packs, 'data pack')) : scoped ? have('Engagement')
      : c.engagementRef ? h('span', { class: 'coach__warn' }, icon('folder', 'ic--sm'), 'Focus an engagement first')
        : add('Data', 'from [my files, r/subreddit or an industry]', 'Add which data to read: files, a subreddit, a publication or an industry'),
  ].filter(Boolean));
  box.hidden = false;
}

function wireComposer() {
  const t = $('#input');
  t.addEventListener('input', () => { autosize(); updateCoach(); });
  t.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); send(t.value); return; }
    if (e.key === 'Tab' && !e.altKey && !e.ctrlKey && !e.metaKey && selectSlot(e.shiftKey)) e.preventDefault();
  });
  $('#composer').addEventListener('submit', (e) => { e.preventDefault(); send(t.value); });
  $('#attachBtn').addEventListener('click', () => openFilePicker());
  $('#fileInput').addEventListener('change', (e) => { addFiles(e.target.files); e.target.value = ''; });
}

function wireVoice() {
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  const mic = $('#micBtn');
  if (!SR) { mic.hidden = true; return; }
  mic.hidden = false;
  const hint = $('#composerHint');
  const hintText = hint.textContent;
  let rec = null;
  mic.addEventListener('click', () => {
    if (rec) { rec.stop(); return; }
    const input = $('#input');
    const base = input.value ? `${input.value.replace(/\s+$/, '')} ` : '';
    rec = new SR();
    rec.lang = navigator.language || 'en-US';
    rec.interimResults = true;
    rec.continuous = true;
    rec.onresult = (e) => {
      let text = '';
      for (const r of e.results) text += r[0].transcript;
      input.value = base + text.trimStart();
      autosize();
    };
    rec.onerror = (e) => {
      toast(e.error === 'not-allowed' || e.error === 'service-not-allowed'
        ? 'Microphone access is blocked. Allow it in the browser to dictate.'
        : e.error === 'no-speech' ? 'No speech heard. Click the microphone and try again.' : 'Dictation stopped.');
    };
    rec.onend = () => { rec = null; mic.setAttribute('aria-pressed', 'false'); mic.setAttribute('aria-label', 'Dictate'); hint.textContent = hintText; $('#input').focus(); };
    try {
      rec.start();
      mic.setAttribute('aria-pressed', 'true');
      mic.setAttribute('aria-label', 'Stop dictating');
      hint.textContent = 'Listening. Click the microphone again to stop.';
    } catch { rec = null; toast('Dictation could not start in this browser.'); }
  });
}

// ---- uploads ---------------------------------------------------------------------------------------
const TEXT_EXT = ['.txt', '.md', '.vtt', '.srt', '.csv'];
const AUDIO_EXT = ['.mp3', '.m4a', '.wav', '.webm', '.mp4', '.ogg'];
// 22 Nov (owner): videos are transcribed on this machine by Whisper large-v3 as a task (videotranscript.py)
const VIDEO_EXT = ['.mp4', '.mov', '.mkv', '.webm', '.avi', '.m4v', '.mpeg', '.mpg', '.wmv', '.3gp'];
const MAX_VIDEO_BYTES = 4 * 1024 * 1024 * 1024;
// Read on this machine (PDF, scanned PDF, Word, PowerPoint, Excel, images): localhic._parse_upload (3 Dec; HiC read them before).
const DOC_EXT = ['.pdf', '.docx', '.doc', '.pptx', '.ppt', '.xlsx', '.xls', '.json', '.xml', '.png', '.jpg', '.jpeg', '.gif', '.webp'];
const extOf = (name) => (String(name).toLowerCase().match(/\.[a-z0-9]+$/) || [''])[0];

function attachmentChip(file) {
  const state = h('span', { class: 'att__state', text: 'Waiting' });
  const bar = h('span', { class: 'att__bar', style: 'width:0%' });
  const remove = h('button', { class: 'iconbtn', type: 'button', 'aria-label': `Remove ${file.name} from this list`, hidden: true, onclick: () => { chip.remove(); syncAttachments(); } }, icon('close', 'ic--sm'));
  const chip = h('div', { class: 'att' }, icon(AUDIO_EXT.includes(extOf(file.name)) ? 'transcript' : 'report', 'ic--sm'),
    h('span', null, h('span', { class: 'att__name', text: file.name }), ' ', state), remove, bar);
  $('#attachments').append(chip);
  syncAttachments();
  return {
    el: chip,
    progress(p, text) { state.textContent = text; bar.style.width = `${p}%`; },
    done(text) { chip.classList.add('att--done'); state.textContent = text; bar.remove(); remove.hidden = false; },
    fail(text) { chip.classList.add('att--failed'); state.textContent = text; bar.remove(); remove.hidden = false; },
  };
}

// ---- files attached in this conversation (plan Part 9 C2) ----------------------------------------------------------
// They live in the conversation's items, so they are saved with it and come back when it is reopened. Every message
// carries the list; files attached since the last message are marked fresh. The agent builds from exactly these.
function conversationFiles() {
  return S.items.filter((i) => i.type === 'files').flatMap((i) => i.files || []);
}

// One line per drop: files added together move together ("Use a new engagement for these files"). 17 Nov full pass:
// one line per file let three documents be split into three engagements.
// (owner, 28 Nov: "Where did the files I selected go? They aren't appearing in my chat message as attached") files
// waiting for the next message are drawn as chips in the message box, each with a way to take it off; the line in the
// conversation appears with the message they were sent with. A file already waiting is not attached twice.
const fileKey = (f, eid) => `${f.engagement_id || eid}:${f.source_id}`;
function recordAttachments(added, eid) {
  const waiting = new Set(conversationFiles().filter((f) => f.fresh).map((f) => fileKey(f)));
  const files = added.filter((f) => f.source_id && !waiting.has(fileKey(f, eid)))
    .map((f) => ({ engagement_id: eid, source_id: f.source_id, name: f.name, fresh: true }));
  if (files.length) {
    const eng = S.engById.get(eid);
    pushItem({ type: 'files', id: `files_${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`,
      engagement: eng ? eng.title : '', files });
  }
  paintAttached();
}

// Take one waiting file off the next message (it stays in the engagement and in "Your files").
function detachFile(key) {
  for (const it of S.items.filter((i) => i.type === 'files')) {
    it.files = (it.files || []).filter((f) => !(f.fresh && fileKey(f) === key));
  }
  const gone = S.items.filter((i) => i.type === 'files' && !(i.files || []).length);
  gone.forEach((i) => { const el = i.id && document.querySelector(`[data-files="${CSS.escape(i.id)}"]`); if (el) el.remove(); });
  S.items = S.items.filter((i) => !gone.includes(i));
  saveConversation();
  paintAttached();
}

// The message box's attached files: one chip per waiting file, a line saying where they will be used, Clear all.
// Upload chips still in progress, or failed, stay as they are; a finished upload's chip gives way to its file's chip.
function paintAttached() {
  const box = $('#attachments');
  if (!box) return;
  const waiting = [];
  const seen = new Set();
  for (const f of conversationFiles()) {
    if (f.fresh && !seen.has(fileKey(f))) { seen.add(fileKey(f)); waiting.push(f); }
  }
  box.querySelectorAll('.att--picked, .attachments__head').forEach((c) => c.remove());
  box.querySelectorAll('.att[data-sid]').forEach((c) => { if (seen.has(`${c.dataset.eid}:${c.dataset.sid}`)) c.remove(); });
  if (waiting.length) {
    const engs = [...new Set(waiting.map((f) => f.engagement_id))];
    const where = engs.length === 1 && S.engById.get(engs[0]) ? `, in ${S.engById.get(engs[0]).title}` : '';
    box.prepend(h('div', { class: 'attachments__head' },
      h('span', { class: 'attachments__say' }, icon('clip', 'ic--sm'), `${plural(waiting.length, 'file')} attached to your next message${where}`),
      waiting.length > 1 ? h('button', { class: 'linkbtn attachments__clear', type: 'button', text: 'Clear all',
        onclick: () => { waiting.forEach((f) => detachFile(fileKey(f))); toast('The files are off your next message. They are still in Your files.'); } }) : null));
    const head = box.querySelector('.attachments__head');
    let after = head;
    for (const f of waiting) {
      const media = /\(transcript\)$|\.(mov|mp4|m4a|mp3|wav|webm|mkv|avi|ogg)$/i.test(f.name || '');
      const other = engs.length > 1 && S.engById.get(f.engagement_id) ? S.engById.get(f.engagement_id).title : '';
      const chip = h('div', { class: 'att att--done att--picked', title: f.name },
        icon(media ? 'transcript' : 'report', 'ic--sm'),
        h('span', null, h('span', { class: 'att__name', text: f.name || f.source_id }), other ? h('span', { class: 'att__state', text: ` ${other}` }) : null),
        h('button', { class: 'iconbtn', type: 'button', 'aria-label': `Take ${f.name || 'this file'} off your next message`,
          onclick: () => detachFile(fileKey(f)) }, icon('close', 'ic--sm')));
      after.after(chip);
      after = chip;
    }
  }
  syncAttachments();
}

// Every file the person has uploaded, whichever engagement it was uploaded in (owner, 25 Nov, E16: files are not
// locked to an engagement). Picked files are attached to the next message; when the message box shows an engagement
// they were not uploaded to, they are copied into it, and the first engagement keeps them.
async function openFilePicker() {
  const st = { q: '', picked: new Map(), files: [] };
  const list = h('div', { class: 'filepick__list', role: 'list' });
  const count = h('span', { class: 'filepick__count' });
  const attach = h('button', { class: 'btn btn--accent', type: 'button', disabled: true }, icon('clip', 'ic--sm'), 'Attach to my next message');
  const paint = () => {
    const q = st.q.trim().toLowerCase();
    const rows = st.files.filter((f) => !q || `${f.title} ${f.engagement}`.toLowerCase().includes(q));
    list.replaceChildren(...(rows.length ? rows.map((f) => {
      const key = `${f.engagement_id}:${f.id}`;
      const box = h('input', { type: 'checkbox', id: `fp-${key}`, checked: st.picked.has(key) ? '' : null });
      box.checked = st.picked.has(key);
      box.addEventListener('change', () => { if (box.checked) st.picked.set(key, f); else st.picked.delete(key); sync(); });
      // removing a file takes two clicks on the row itself (the viewer shows no confirm dialog), and can be undone
      const rm = h('button', { class: 'linkbtn filepick__rm', type: 'button', text: 'Remove' });
      rm.addEventListener('click', async (ev) => {
        ev.preventDefault(); ev.stopPropagation();
        if (rm.dataset.sure !== '1') { rm.dataset.sure = '1'; rm.textContent = 'Remove from your files?'; setTimeout(() => { rm.dataset.sure = ''; rm.textContent = 'Remove'; }, 4000); return; }
        try {
          await api(`/api/engagements/${encodeURIComponent(f.engagement_id)}/files/${encodeURIComponent(f.id)}/remove`, { method: 'POST', json: { removed: true } });
          st.files = st.files.filter((x) => x !== f);
          st.picked.delete(key);
          paint(); sync();
          toast(`${f.title || f.id} was removed from your files. Work already made from it keeps it.`);
        } catch (e) { toast((e && e.message) || 'That file could not be removed.'); }
      });
      return h('label', { class: 'filepick__row', role: 'listitem', for: `fp-${key}` }, box,
        h('span', { class: 'filepick__name', text: f.title || f.id }),
        h('span', { class: 'filepick__meta', text: `${f.engagement}${f.added ? ` · ${P.ago(f.added)}` : ''}` }), rm);
    }) : [h('p', { class: 'panel__sub', text: st.files.length ? 'No file matches.' : 'No files have been uploaded yet.' })]));
  };
  const sync = () => {
    const n = st.picked.size;
    attach.disabled = !n;
    count.textContent = n ? `${plural(n, 'file')} picked` : `${plural(st.files.length, 'file')} uploaded so far`;
  };
  const search = h('input', { class: 'packpanel__filter', type: 'search', id: 'filepickSearch', placeholder: 'Find a file by its name or its engagement', 'aria-label': 'Find a file' });
  search.addEventListener('input', () => { st.q = search.value; paint(); });
  attach.addEventListener('click', async () => {
    attach.disabled = true;
    const picked = [...st.picked.values()];
    // where they are used: the engagement in the message box, else the engagement the first file was uploaded to
    const target = (S.focus && S.engById.has(S.focus)) ? S.focus : picked[0].engagement_id;
    try {
      const away = picked.filter((f) => f.engagement_id !== target);
      let map = {};
      if (away.length) {
        const r = await api(`/api/engagements/${encodeURIComponent(target)}/files/use`, { method: 'POST',
          json: { files: away.map((f) => ({ engagement_id: f.engagement_id, id: f.id })) } });
        map = r.source_ids || {};
      }
      const added = picked.map((f) => ({ name: f.title || f.id,
        source_id: f.engagement_id === target ? f.id : map[`${f.engagement_id}:${f.id}`] })).filter((f) => f.source_id);
      if (!added.length) throw new Error('Those files could not be attached.');
      if (!S.focus) setFocus(target);
      recordAttachments(added, target);
      closeSheet();
      toast(`${plural(added.length, 'file')} attached to your next message.`);
      if (!$('#input').value.trim()) setDockSuggest([{ label: 'Analyze the attached files', text: 'Analyze the attached files' }]);
      $('#input').focus();
    } catch (e) {
      attach.disabled = false;
      toast((e && e.message) || 'Those files could not be attached.');
    }
  });
  openSheet({ title: 'Your files', size: 'work', sub: 'Every file you have uploaded, from any engagement. Pick any of them for your next message, or add new ones.', body: h('div', { class: 'panel filepick' },
    h('div', { class: 'filepick__bar' },
      h('button', { class: 'btn', type: 'button', onclick: () => { closeSheet(); $('#fileInput').click(); } }, icon('clip', 'ic--sm'), 'Upload from this computer'),
      search),
    list,
    h('div', { class: 'filepick__foot' }, count, attach)) });
  list.replaceChildren(h('p', { class: 'panel__sub', text: 'Loading your files.' }));
  try {
    st.files = (await api('/api/files')).files || [];
  } catch { st.files = []; }
  paint();
  sync();
}

function filesEl(item) {
  // files not yet sent are shown in the message box (paintAttached); their line joins the conversation when sent
  if (!item.id) item.id = `files_${Math.random().toString(36).slice(2, 10)}`;
  if ((item.files || []).length && item.files.every((f) => f.fresh)) return h('div', { 'data-files': item.id, hidden: true });
  const names = (item.files || []).map((f) => f.name).join(', ');
  const label = h('span', { text: `Attached${item.engagement ? ` to ${item.engagement}` : ''}: ${names}` });
  // C4: files that belong somewhere else get an engagement of their own in one click (copied; nothing is lost)
  const move = item.files && item.files.length && !item.rehomed ? h('button', {
    class: 'linkbtn', type: 'button', text: 'Use a new engagement for these files',
    onclick: async () => {
      move.disabled = true;
      try {
        const from = item.files[0].engagement_id;
        const r = await api(`/api/engagements/${encodeURIComponent(from)}/uploads/new-engagement`, {
          method: 'POST', json: { source_ids: item.files.map((f) => f.source_id) } });
        item.files = item.files.map((f) => ({ ...f, engagement_id: r.engagement_id, source_id: r.source_ids[f.source_id] || f.source_id }));
        item.engagement = r.title;
        item.rehomed = true;
        saveConversation();
        await refreshEngagements();
        setFocus(r.engagement_id);
        label.textContent = `Attached to ${r.title}: ${names}`;
        move.remove();
        toast(`The files now have their own engagement: ${r.title}`);
      } catch {
        move.disabled = false;
        toast('Could not start a new engagement for these files. Try again.');
      }
    },
  }) : null;
  return h('div', { class: 'msg msg--files', 'data-files': item.id }, icon('clip', 'ic--sm'), label, move);
}

// After a message is sent, the files it carried take their line in the conversation, above the message.
function showSentFiles() {
  for (const it of S.items.filter((i) => i.type === 'files' && i.id)) {
    const el = document.querySelector(`[data-files="${CSS.escape(it.id)}"][hidden]`);
    if (el && !(it.files || []).some((f) => f.fresh)) el.replaceWith(filesEl(it));
  }
}

function syncAttachments() {
  const box = $('#attachments');
  box.hidden = !box.childElementCount;
}

function uploadErr(status) {
  if (status === 413) return 'Audio over 25 MB. Split the recording and add the parts.';
  if (status === 415) return 'Not a supported file type.';
  if (status === 502) return 'The recording could not be transcribed. Try a clearer or shorter file.';
  if (status === 404) return 'The engagement could not be found.';
  if (status === 503) return 'Reading this kind of file needs HiC running. Text, CSV and audio work without it.';
  if (status === 422) return 'No readable text was found in this file.';
  if (status === 0) return 'The upload did not reach the service.';
  return 'The upload failed. Try again.';
}

function uploadOne(file, eid) {
  const shown = attachmentChip(file);
  const chip = { ...shown, fail(text) { shown.fail(text); noteForAgent(`The upload of "${file.name}" did not work (${text}); that file is not in the engagement`); } };
  const video = VIDEO_EXT.includes(extOf(file.name)) || (AUDIO_EXT.includes(extOf(file.name)) && file.size > 25 * 1024 * 1024);
  const audio = AUDIO_EXT.includes(extOf(file.name)) && !video;
  if (!TEXT_EXT.includes(extOf(file.name)) && !DOC_EXT.includes(extOf(file.name)) && !audio && !video) {
    chip.fail('Not a supported file type. Use a document, an image, text, subtitles, CSV, audio or video.');
    return Promise.resolve(false);
  }
  if (video && file.size > MAX_VIDEO_BYTES) {
    chip.fail('Files over 4 GB cannot be transcribed here.');
    return Promise.resolve(false);
  }
  if (!video && file.size > 25 * 1024 * 1024) {
    chip.fail(audio ? 'Audio over 25 MB. Split the recording and add the parts.' : 'File over 25 MB.');
    return Promise.resolve(false);
  }
  return new Promise((resolve) => {
    const xhr = new XMLHttpRequest();
    xhr.open('POST', `/api/engagements/${encodeURIComponent(eid)}/uploads`);
    xhr.upload.onprogress = (e) => { if (e.lengthComputable) { const p = Math.round((e.loaded / e.total) * 100); chip.progress(p, `Uploading ${p}%`); } };
    xhr.upload.onload = () => chip.progress(100, video ? 'Starting the transcript' : audio ? 'Transcribing' : DOC_EXT.includes(extOf(file.name)) ? 'Reading' : 'Adding');
    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300 && video) {
        // the transcript is a task with its own card (Fetcher, Transcriber, Writer, Archivist) and its downloads
        let tid = '';
        try { tid = String(JSON.parse(xhr.responseText).task_id || ''); } catch { tid = ''; }
        chip.done(tid ? 'Uploaded; its card is in the conversation' : 'Uploaded; Whisper large-v3 is transcribing it');
        noteForAgent(`"${file.name}" was attached and is being transcribed as its own task; its transcript becomes a source when done`);
        if (tid) refreshTask(tid);
        refreshAll();
        resolve(tid ? { name: file.name, task_id: tid, recording: true } : true);
        return;
      }
      if (xhr.status >= 200 && xhr.status < 300) {
        const eng = S.engById.get(eid);
        const where = eng ? ` to ${eng.title}` : '';
        chip.done(audio ? `Transcribed and added${where}` : `Added${where}`);   // C4: the person sees where the file went
        let sid = '';
        try { sid = String(JSON.parse(xhr.responseText).source_id || ''); } catch { /* the file is added; it just is not listed */ }
        // the upload chip gives way to the file's attached chip once the drop is recorded (paintAttached)
        if (sid) { shown.el.dataset.eid = eid; shown.el.dataset.sid = sid; }
        resolve(sid ? { name: file.name, source_id: sid } : true);
        return;
      }
      // the server's own reason is shown when it gives one (25 Nov: an incomplete recording said only that it failed)
      let why = '';
      try { why = String(JSON.parse(xhr.responseText).detail || ''); } catch { why = ''; }
      chip.fail(xhr.status === 422 && why ? why[0].toUpperCase() + why.slice(1) : uploadErr(xhr.status));
      resolve(false);
    };
    xhr.onerror = () => { chip.fail(uploadErr(0)); resolve(false); };
    const fd = new FormData();
    fd.append('file', file, file.name);
    fd.append('title', file.name);
    if (S.conv) fd.append('conversation', S.conv);
    xhr.send(fd);
  });
}

async function addFiles(fileList) {
  const files = [...(fileList || [])];
  if (!files.length) return;
  let eid = S.focus && S.engById.has(S.focus) ? S.focus : null;
  const usable = files.filter((f) => TEXT_EXT.includes(extOf(f.name)) || DOC_EXT.includes(extOf(f.name)) || AUDIO_EXT.includes(extOf(f.name)) || VIDEO_EXT.includes(extOf(f.name)));
  if (!eid && usable.length) {
    const title = P.engagementTitleFromFile(usable[0].name);
    try {
      const r = await api('/api/engagements', { method: 'POST', json: {
        title, objective: `Find what matters in the uploaded file${usable.length > 1 ? 's' : ''}: ${usable.map((f) => f.name).join(', ')}`.slice(0, 500) } });
      eid = r.id;
      await refreshEngagements();
      setFocus(eid);
      toast(`Started an engagement for your files: ${title}`);
    } catch {
      toast('Could not start an engagement for these files. Try again.');
      return;
    }
  }
  let ok = 0;
  const added = [];
  // QA 25 Nov (E15): attached recordings are a request. They get one entry in the conversation, with a card for each
  // recording the moment its upload is accepted; any number of recordings, transcribed one after another.
  let rec = null;
  if (files.some((f) => VIDEO_EXT.includes(extOf(f.name)) || AUDIO_EXT.includes(extOf(f.name)))) {
    try { await ensureConv(); } catch { /* the cards still appear; they are just not tied to a conversation */ }
  }
  for (const f of files) {
    const r = await uploadOne(f, eid);
    if (r) ok++;
    if (r && r.source_id) added.push(r);
    if (r && r.recording) {
      if (!rec) {
        rec = { type: 'recordings', id: `rec_${Date.now()}`, engagement_id: eid, files: [{ name: r.name, task_id: r.task_id }] };
        pushItem(rec);
      } else {
        rec.files.push({ name: r.name, task_id: r.task_id });
        saveConversation();
        const box = document.querySelector(`[data-recordings="${rec.id}"]`);
        if (box) box.replaceWith(itemEl(rec));
        scrollToEnd(true);
      }
    }
  }
  if (added.length) recordAttachments(added, eid);
  if (ok) {
    setDockSuggest([{ label: 'Analyze the uploaded files in this engagement', text: 'Analyze the uploaded files in this engagement' }]);
    $('#input').focus();
  }
}

function wireDrop() {
  let depth = 0;
  const zone = $('#dropzone');
  const hasFiles = (e) => [...((e.dataTransfer && e.dataTransfer.types) || [])].includes('Files');
  const show = () => {
    const e = S.focus && S.engById.get(S.focus);
    $('#dropTitle').textContent = e ? `Drop files to add them to ${e.title}` : 'Drop files to start an engagement with them';
    zone.hidden = false;
  };
  window.addEventListener('dragenter', (e) => { if (!hasFiles(e)) return; e.preventDefault(); depth++; show(); });
  window.addEventListener('dragover', (e) => { if (!hasFiles(e)) return; e.preventDefault(); e.dataTransfer.dropEffect = 'copy'; });
  window.addEventListener('dragleave', (e) => { if (!hasFiles(e)) return; depth = Math.max(0, depth - 1); if (!depth) zone.hidden = true; });
  window.addEventListener('drop', (e) => {
    if (!hasFiles(e)) return;
    e.preventDefault();
    depth = 0;
    zone.hidden = true;
    addFiles(e.dataTransfer.files);
  });
}

// ---- sheet: drawers and the viewer ------------------------------------------------------------------
let lastFocus = null;
function setSheetSub(text) {
  const el = $('#sheetSub');
  el.textContent = text || '';
  el.title = text || '';
  el.hidden = !text;
}

function openSheet({ title, sub = '', size = '', body, actions = [] }) {
  const sheet = $('#sheet');
  lastFocus = document.activeElement;
  sheet.className = `sheet${size ? ` sheet--${size}` : ''}`;
  $('#sheetTitle').textContent = title;
  setSheetSub(sub);
  $('#sheetActions').replaceChildren(...actions);
  $('#sheetBody').replaceChildren(body);
  $('#sheetBody').scrollTop = 0;
  sheet.hidden = false;
  $('#sheetPanel').focus({ preventScroll: true });       // Tab reaches the close button; no box drawn on open (26 Nov)
}

function closeSheet() {
  const sheet = $('#sheet');
  if (sheet.hidden) return;
  sheet.hidden = true;
  $('#sheetBody').replaceChildren();
  if (lastFocus && lastFocus.isConnected) lastFocus.focus();
}

function wireSheet() {
  $('#sheet').addEventListener('click', (e) => { if (e.target.closest('[data-close]')) closeSheet(); });
  document.addEventListener('keydown', (e) => {
    if (e.key !== 'Escape') return;
    if (!$('#sheet').hidden) closeSheet();
    else if ($('#rail').classList.contains('is-open')) closeRail();
  });
  // Keep keyboard focus inside the open sheet.
  $('#sheetPanel').addEventListener('keydown', (e) => {
    if (e.key !== 'Tab') return;
    const f = [...$('#sheetPanel').querySelectorAll('button, a[href], input, select, textarea, iframe, [tabindex]:not([tabindex="-1"])')].filter((x) => !x.hidden && x.offsetParent !== null);
    if (!f.length) return;
    if (e.shiftKey && document.activeElement === f[0]) { e.preventDefault(); f[f.length - 1].focus(); }
    else if (!e.shiftKey && document.activeElement === f[f.length - 1]) { e.preventDefault(); f[0].focus(); }
  });
  document.querySelectorAll('[data-panel]').forEach((b) => b.addEventListener('click', () => { closeRail(); openPanel(b.dataset.panel); }));
}

function openTask(tid) {
  const t = S.full.get(tid);
  const k = t ? P.kindOfTask(t) : P.kindOfTask(S.tasks.find((x) => x.id === tid) || {});
  openSheet({ title: k.label, size: 'wide', body: taskCard(tid, { full: true }) });
}

function openMedia(item) {
  const label = item.kind === 'video' ? 'Video' : 'Image';
  const eng = S.engById.get(item.eid);
  const media = item.kind === 'video'
    ? h('video', { src: item.view, controls: true, preload: 'metadata', playsinline: true })
    : h('img', { src: item.view, alt: eng ? `Image for ${eng.title}` : 'Image' });
  openSheet({
    title: label, size: 'wide',
    actions: [h('a', { class: 'btn btn--quiet', href: item.view, target: '_blank', rel: 'noopener noreferrer' }, icon('external', 'ic--sm'), 'Open in a new tab')],
    body: h('div', { class: 'mediaview' },
      eng ? h('p', { class: 'panel__sub', text: `${label} for ${eng.title}, made ${P.ago(item.ts)}.` }) : null,
      media, suggestEl(P.nextAfterMedia(item.kind), 'What next', item.eid)),
  });
}

function openTaskSet(ids, title) {
  if (ids.length === 1) { openTask(ids[0]); return; }
  const items = ids.length ? ids.map((id) => ({ type: 'task', key: id })) : workItems();
  openSheet({ title, size: 'work', body: h('div', { class: 'workgrid' }, items.map(workCard)) });
}

function openApprovals() {
  openSheet({ title: 'Waiting for your approval', body: h('div', { class: 'panel' },
    S.approvals.length ? S.approvals.map((a) => approvalCard(a)) : h('div', { class: 'empty' }, h('p', { text: 'Nothing is waiting for your approval.' }))) });
}

// The Library (Gap 1). Redesigned 26 Nov on the owner's note: "the three panel layout feels sloppy, hard to navigate,
// and the interface isn't as polished as the rest of the system". One search bar, one row of filter menus, the results
// beside the source being read; picked rows gather in a bar under the results and join the engagement in focus.
const LIB_MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const libDate = (d) => {
  const m = /^(\d{4})-(\d{2})(?:-(\d{2}))?/.exec(String(d || ''));
  return m && +m[2] >= 1 && +m[2] <= 12 ? [m[3] ? String(+m[3]) : '', LIB_MONTHS[+m[2] - 1], m[1]].filter(Boolean).join(' ') : '';
};
const libPack = (v) => (v === 'none' ? 'No pack' : String(v || '').replace(/_/g, ' ').replace(/^./, (c) => c.toUpperCase()));
const libEsc = (s) => String(s).replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
const LIB_KIND = { web: 'globe', upload: 'report', document: 'report', transcript: 'transcript', social: 'social', video: 'video',
  article: 'globe', reddit: 'social', analysis: 'spark', reference: 'book', collected: 'globe' };

function libTitle(it) {
  // "PYMNTS: Convenience Beats Price" reads "Convenience Beats Price" beside its publisher; a short " | Site" tail goes
  let t = String(it.title || '').trim();
  const pub = String(it.publisher || '').trim();
  if (pub) t = t.replace(new RegExp(`^${libEsc(pub)}(?:\\.[a-z]{2,6})?\\s*[:|]\\s+`, 'i'), '');
  const tail = /\s+\|\s+[^|]{1,30}$/.exec(t);
  if (tail && t.length - tail[0].length >= 24) t = t.slice(0, t.length - tail[0].length);
  return t || String(it.title || '');
}

function libMarks(text, words) {
  // the searched words marked in the source's text; the source stays text, nothing in it is parsed as markup
  if (!words.length) return [text];
  const re = new RegExp(`(${words.map(libEsc).join('|')})`, 'gi');
  const low = words.map((w) => w.toLowerCase());
  const out = [];
  let n = 0;
  for (const part of String(text).split(re)) {
    if (!part) continue;
    if (n < 400 && low.includes(part.toLowerCase())) { out.push(h('mark', { text: part })); n += 1; } else out.push(part);
  }
  return out;
}

function libSnippet(it) {
  // the index marks the matched words with [[ ]]; without a match, an opening that repeats the title is skipped
  let s = String(it.snippet || '');
  if (!s.includes('[[')) {
    for (const t of [String(it.title || ''), libTitle(it)]) {
      if (t && s.toLowerCase().startsWith(t.toLowerCase())) { s = s.slice(t.length).replace(/^[\s.:|-]+/, ''); break; }
    }
    return s ? [s] : [];
  }
  return s.split(/(\[\[[^\]]*\]\])/).filter(Boolean).map((p) => (p.startsWith('[[') ? h('mark', { text: p.slice(2, -2) }) : p.replace(/\[\[|\]\]/g, '')));
}

function libMenu(root, { label, rows, value, fmt, onPick }) {
  // a filter menu: the button names the filter and its value; the list finds as the person types when it is long
  const cur = rows.find((r) => r.value === value);
  const btn = h('button', { class: `libf${value ? ' is-on' : ''}`, type: 'button', 'aria-haspopup': 'listbox', 'aria-expanded': 'false' },
    h('span', { class: 'libf__label', text: label }), value ? h('span', { class: 'libf__val', text: fmt(cur || { value }) }) : null,
    icon('chevron', 'libf__chev'));
  let pop = null;
  const outside = (ev) => { if (pop && !pop.contains(ev.target) && !btn.contains(ev.target)) close(false); };
  function close(refocus) {
    if (!pop) return;
    pop.remove();
    pop = null;
    btn.setAttribute('aria-expanded', 'false');
    document.removeEventListener('pointerdown', outside, true);
    if (root._closeMenu === closeMe) root._closeMenu = null;
    if (refocus) btn.focus();
  }
  const closeMe = () => close(false);
  function open() {
    if (root._closeMenu) root._closeMenu();
    const find = rows.length > 8 ? h('input', { class: 'libf__find', type: 'search', placeholder: `Find ${label.toLowerCase()}`, 'aria-label': `Find ${label.toLowerCase()}` }) : null;
    const list = h('div', { class: 'libf__list', role: 'listbox', 'aria-label': label });
    const opt = (r, text, count) => {
      const on = (r ? r.value : '') === (value || '');
      return h('button', { class: `libf__opt${on ? ' is-on' : ''}`, type: 'button', role: 'option', 'aria-selected': String(on),
        onclick: () => { close(false); onPick(r ? r.value : ''); } },
      h('span', { class: 'libf__check' }, icon('check')), h('span', { class: 'libf__text', text }),
      count != null ? h('span', { class: 'libf__count mono', text: String(count) }) : null);
    };
    const draw = () => {
      const f = find ? find.value.trim().toLowerCase() : '';
      const shown = rows.filter((r) => !f || fmt(r).toLowerCase().includes(f));
      list.replaceChildren(...[f ? null : opt(null, `Any ${label.toLowerCase()}`, null), ...shown.map((r) => opt(r, fmt(r), r.count)),
        shown.length ? null : h('p', { class: 'libf__none', text: 'No match.' })].filter(Boolean));
    };
    draw();
    if (find) find.addEventListener('input', draw);
    pop = h('div', { class: 'libf__pop' }, find, list);
    pop.addEventListener('keydown', (ev) => {
      if (ev.key === 'Escape') { ev.stopPropagation(); close(true); return; }
      if (ev.key === 'ArrowDown' || ev.key === 'ArrowUp') {
        ev.preventDefault();
        const opts = [...pop.querySelectorAll('.libf__opt')];
        const i = opts.indexOf(document.activeElement);
        const n = ev.key === 'ArrowDown' ? Math.min(opts.length - 1, i + 1) : Math.max(0, i - 1);
        if (opts[n]) opts[n].focus();
      }
    });
    root.append(pop);
    const rb = root.getBoundingClientRect();
    const bb = btn.getBoundingClientRect();
    const w = Math.min(320, rb.width - 24);
    pop.style.width = `${w}px`;
    pop.style.left = `${Math.max(12, Math.min(bb.left - rb.left, rb.width - w - 12))}px`;
    pop.style.top = `${bb.bottom - rb.top + 6}px`;
    btn.setAttribute('aria-expanded', 'true');
    root._closeMenu = closeMe;
    document.addEventListener('pointerdown', outside, true);
    (find || pop.querySelector('.libf__opt.is-on') || pop.querySelector('.libf__opt') || btn).focus();
  }
  btn.addEventListener('click', (ev) => { ev.stopPropagation(); if (pop) close(true); else open(); });
  return btn;
}

// One Library source as a file, in the task card's Download style. The text is the source's own words (a transcript
// keeps its time marks) under its title, publisher, date and address.
const LIB_DL = [['txt', 'Text', 'Plain text'], ['md', 'Markdown', 'Markdown, with the address as a link'],
  ['docx', 'Word', 'A Word document'], ['pdf', 'PDF', 'US Letter pages with selectable text']];
function libDownloadsEl(d) {
  return h('div', { class: 'dl lib__dl', role: 'group', 'aria-label': 'Download this source' },
    h('span', { class: 'dl__label' }, icon('download', 'ic--sm'), 'Download'),
    ...LIB_DL.map(([fmt, word, title]) => {
      const b = h('button', { class: 'dl__btn', type: 'button', title }, h('span', { class: 'dl__word', text: word }));
      b.addEventListener('click', () => fetchDownload(`/api/library/item/${encodeURIComponent(d.id)}/download/${fmt}`, word, b, `source.${fmt}`));
      return b;
    }));
}

function openLibrary() {
  const st = { q: '', engagement: '', pack: '', publisher: '', period: '', kind: '', collection: '', project: '', picked: new Set(), seq: 0,
    limit: 60, open: '', items: new Map(), total: 0 };
  const root = h('div', { class: 'lib' });
  const input = h('input', { class: 'lib__q', type: 'search', placeholder: 'Search everything collected: words, a publisher, a subject',
    'aria-label': 'Search the library', autocomplete: 'off', spellcheck: 'false' });
  const count = h('p', { class: 'lib__count', 'aria-live': 'polite' });
  const filters = h('div', { class: 'lib__filters', role: 'toolbar', 'aria-label': 'Filters' });
  const list = h('div', { class: 'lib__list', role: 'list', 'aria-label': 'Sources' });
  const pickedN = h('span', { class: 'lib__pickedn' });
  const addBtn = h('button', { class: 'btn btn--accent lib__add', type: 'button' }, 'Add');
  // (owner, 28 Nov: "download articles, transcripts of videos, etc., directly from the library") the picked sources
  // as one zip: a Markdown file each, opening with where it came from, and sources.csv listing them
  const dlAll = h('button', { class: 'lib__dlall', type: 'button', title: 'A zip with one Markdown file per source and a list of them' },
    icon('download', 'ic--sm'), h('span', { class: 'dl__word', text: 'Download' }));
  dlAll.addEventListener('click', () => fetchDownload('/api/library/download', 'Download', dlAll, 'library-sources.zip',
    { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ ids: [...st.picked] }) }));
  const selbar = h('div', { class: 'lib__sel', hidden: true }, pickedN,
    h('button', { class: 'lib__clear', type: 'button', onclick: () => { st.picked.clear(); syncPicked(); } }, 'Clear'), dlAll, addBtn);
  const reader = h('div', { class: 'lib__reader', tabindex: '-1' });
  const focusTitle = () => (S.focus && S.engById.get(S.focus) ? S.engById.get(S.focus).title || '' : '');
  const words = () => st.q.split(/\s+/).map((w) => w.replace(/[^\p{L}\p{N}'-]/gu, '')).filter((w) => w.length > 1);
  const empty = () => reader.replaceChildren(h('div', { class: 'lib__empty' },
    h('span', { class: 'lib__emptyic' }, icon('book')), h('p', { text: 'Choose a source to read it here.' })));

  // A large pick goes in turns of 100 (the server's ADD_MAX) with its progress on the button; it used to send all of
  // them and the server kept the first 40 without saying so.
  const addTo = async (ids, btn) => {
    if (!S.focus) { toast('Open an engagement first: picked sources join the engagement you are working in.'); return null; }
    const out = { added: [], skipped: 0 };
    for (let i = 0; i < ids.length; i += 100) {
      if (btn && ids.length > 100) btn.textContent = `Adding ${Math.min(i + 100, ids.length)} of ${ids.length}`;
      const r = await api('/api/library/add', { method: 'POST', json: { ids: ids.slice(i, i + 100), engagement_id: S.focus } });
      out.added.push(...r.added);
      out.skipped += r.skipped;
    }
    toast(`${out.added.length} added to ${focusTitle() || 'this engagement'}${out.skipped ? `; ${out.skipped} already there` : ''}.`);
    refreshStudio(S.focus);
    return out;
  };

  // (owner, 28 Nov: "the library needs a Select All/Select None toggle because there are so many files") one row above
  // the list: select every source shown, or none; once all shown are picked and the search matches more, every match.
  const selBox = h('input', { type: 'checkbox', class: 'lib__box', id: 'libSelAll' });
  const selWord = h('label', { class: 'lib__selword', for: 'libSelAll' });
  const selMeta = h('span', { class: 'lib__selmeta' });
  const selMore = h('button', { class: 'linkbtn lib__selmore', type: 'button', hidden: true });
  const selall = h('div', { class: 'lib__selall', hidden: true }, selBox, selWord, selMeta, selMore);
  const shownIds = () => [...st.items.keys()];
  const paintSelAll = () => {
    const shown = shownIds();
    const on = shown.filter((id) => st.picked.has(id)).length;
    const all = shown.length > 0 && on === shown.length;
    selall.hidden = !shown.length;
    selBox.checked = all;
    selBox.indeterminate = on > 0 && !all;
    selWord.textContent = all ? 'Select none' : 'Select all';
    selMeta.textContent = st.total > shown.length ? `${shown.length} shown of ${st.total}` : `${shown.length} shown`;
    const rest = Math.min(st.total, 1000);
    selMore.hidden = !(all && st.total > shown.length && st.picked.size < rest);
    selMore.textContent = `Select all ${rest === st.total ? rest : `${rest} of the ${st.total}`} matching`;
  };
  selBox.addEventListener('change', () => {
    if (selBox.checked) shownIds().forEach((id) => st.picked.add(id)); else st.picked.clear();
    syncPicked();
  });
  selMore.addEventListener('click', async () => {
    selMore.disabled = true;
    try {
      const p = new URLSearchParams({ q: st.q, engagement: st.engagement, pack: st.pack, publisher: st.publisher, period: st.period,
        kind: st.kind, collection: st.collection, project: st.project });
      const r = await api(`/api/library/ids?${p}`);
      r.ids.forEach((id) => st.picked.add(id));
      syncPicked();
      if (r.capped) toast(`The first ${r.ids.length} of ${r.total} matches are picked. Narrow the search or a filter for the rest.`);
    } catch { toast('The matches could not be picked just now.'); }
    selMore.disabled = false;
  });

  const syncPicked = () => {
    const n = st.picked.size;
    selbar.hidden = !n;
    pickedN.textContent = `${n} picked`;
    paintSelAll();
    const t = focusTitle();
    addBtn.textContent = t ? `Add to ${t}` : 'Add to an engagement';
    addBtn.title = addBtn.textContent;
    list.querySelectorAll('.lib__row').forEach((row) => {
      const on = st.picked.has(row.dataset.id);
      row.classList.toggle('is-picked', on);
      const b = row.querySelector('.lib__box');
      if (b) b.checked = on;
    });
  };
  addBtn.addEventListener('click', async () => {
    addBtn.disabled = true;
    try {
      if (await addTo([...st.picked], addBtn)) { st.picked.clear(); syncPicked(); run(); }
    } catch (e) { toast((e && e.message) || 'Could not add them.'); }
    addBtn.disabled = false;
    syncPicked();                                    // the button's label back from "Adding 200 of 678"
  });

  const show = async (it, row) => {
    st.open = it.id;
    list.querySelectorAll('.lib__row.is-open').forEach((x) => x.classList.remove('is-open'));
    if (row) row.classList.add('is-open');
    root.classList.add('lib--reading');
    reader.replaceChildren(h('p', { class: 'lib__loading', text: 'Opening.' }));
    let d;
    try { d = await api(`/api/library/item/${encodeURIComponent(it.id)}`); } catch {
      if (st.open === it.id) reader.replaceChildren(h('p', { class: 'lib__loading', text: 'That source could not be opened.' }));
      return;
    }
    if (st.open !== it.id) return;
    const here = !!S.focus && d.engagement_id === S.focus;
    const one = h('button', { class: 'lib__act', type: 'button', disabled: here ? '' : null }, icon(here ? 'check' : 'plus'),
      here ? 'In this engagement' : (S.focus ? 'Add to this engagement' : 'Add to an engagement'));
    one.addEventListener('click', async () => {
      one.disabled = true;
      try { if (await addTo([d.id])) one.replaceChildren(icon('check'), 'Added'); else one.disabled = false; } catch (e) {
        toast((e && e.message) || 'Could not add it.');
        one.disabled = false;
      }
    });
    const kick = [d.publisher, libDate(d.date) || 'Undated', d.pack && d.pack !== 'general' ? `${libPack(d.pack)} pack` : ''].filter(Boolean).join(' · ');
    const w = words();
    const paras = String(d.text || '').split(/\n\s*\n/).map((p) => p.trim()).filter(Boolean).slice(0, 600);
    const vidm = /(?:youtube\.com\/(?:watch\?(?:[^ ]*&)?v=|shorts\/|live\/|embed\/)|youtu\.be\/)([A-Za-z0-9_-]{11})/.exec(d.url || d.document_url || '');
    const vid = vidm ? vidm[1] : '';
    reader.replaceChildren(h('article', { class: 'lib__doc' },
      h('button', { class: 'lib__back', type: 'button', onclick: () => { root.classList.remove('lib--reading'); if (row && row.isConnected) row.focus(); } },
        icon('back'), 'Results'),
      h('p', { class: 'lib__kicker' }, icon(LIB_KIND[d.kind] || LIB_KIND[it.kind] || 'report'), h('span', { text: [d.kind_label && d.kind !== 'collected' ? d.kind_label : '', kick].filter(Boolean).join(' · ') })),
      h('h2', { class: 'lib__doctitle', text: libTitle(d) }),
      d.kind === 'analysis' ? h('p', { class: 'lib__note lib__note--analysis', text: "Written by the earlier research system's models from the research, not a source. Kept for reading; never cited as evidence." }) : null,
      d.restored && d.restored.status === 'restored' && d.restored.via === 'video transcript' ? h('p', { class: 'lib__note' }, icon('check'), h('span', {
        text: /whisper/i.test(d.restored.method || '') ? 'Transcribed on this machine by Whisper large-v3 from the video\'s sound. Each time opens the video at that moment.'
          : 'Transcript from the video\'s published captions. Each time opens the video at that moment.' })) : null,
      d.restored && d.restored.status === 'restored' && d.restored.via !== 'video transcript' ? h('p', { class: 'lib__note' }, icon('check'), h('span', { text: (d.restored.via === 'linked PDF'
        ? 'Full text restored from the PDF this page links to' : d.restored.via === 'linked article' ? 'Full text restored from the article this page links to'
          : 'Full text restored from the original address') + (d.restored.rendered ? (d.restored.gate ? ', read in a browser after accepting its notice.' : ', read in a browser.') : '.') })) : null,
      d.kind === 'video' && /not transcribed yet/.test(JSON.stringify(d.flags || '')) ? h('p', { class: 'lib__note', text: 'Only the video\'s title and description so far; its transcript is being made.' }) : null,
      h('div', { class: 'lib__acts' }, d.url ? h('a', { class: 'lib__act', href: d.url, target: '_blank', rel: 'noopener noreferrer' }, icon('external'), d.kind === 'video' ? 'Watch the video' : 'Open the original') : null,
        d.document_url && d.document_url !== d.url ? h('a', { class: 'lib__act', href: d.document_url, target: '_blank', rel: 'noopener noreferrer' }, icon('report'), 'Open the document read') : null,
        d.is_evidence === false ? null : one),
      libDownloadsEl(d),
      h('p', { class: 'lib__docmeta', text: [d.collection === 'HiC library' ? 'From the earlier research library' : (d.engagement ? `Collected in ${d.engagement}` : ''),
        d.projects && d.projects.length ? `collected for ${d.projects.slice(0, 2).join('; ')}` : '', d.copies ? `${d.copies + 1} copies merged` : ''].filter(Boolean).join(' · ') }),
      d.tags && d.tags.length ? h('div', { class: 'lib__tags lib__tags--doc' }, ...d.tags.slice(0, 10).map((t) => h('span', { class: 'lib__tag', text: t }))) : null,
      h('div', { class: 'lib__doctext' }, ...paras.map((p) => {
        if (/^#{1,6}\s/.test(p)) return h('h3', { class: 'lib__dochead' }, ...libMarks(p.replace(/^#{1,6}\s+/, ''), w));   // a markdown heading, drawn as one
        const at = vid ? /^\[(?:(\d+):)?(\d{1,2}):(\d{2})\]\s*/.exec(p) : null;          // a video's time mark opens the video there
        if (!at) return h('p', {}, ...libMarks(p, w));
        const secs = (+(at[1] || 0)) * 3600 + (+at[2]) * 60 + (+at[3]);
        return h('p', {}, h('a', { class: 'lib__time', href: `https://www.youtube.com/watch?v=${vid}&t=${secs}s`, target: '_blank', rel: 'noopener noreferrer',
          text: at[0].trim().replace(/[[\]]/g, '') }), ' ', ...libMarks(p.slice(at[0].length), w));
      }))));
    reader.scrollTop = 0;
  };

  const rowEl = (it) => {
    const box = h('input', { type: 'checkbox', class: 'lib__box', 'aria-label': `Pick ${libTitle(it)}`, checked: st.picked.has(it.id) ? '' : null,
      onclick: (ev) => { ev.stopPropagation(); if (ev.target.checked) st.picked.add(it.id); else st.picked.delete(it.id); syncPicked(); } });
    const snip = libSnippet(it);
    const row = h('div', { class: `lib__row${st.open === it.id ? ' is-open' : ''}${st.picked.has(it.id) ? ' is-picked' : ''}`, role: 'listitem', tabindex: '0', 'data-id': it.id },
      box,
      h('div', { class: 'lib__main' },
        h('p', { class: 'lib__rowmeta' }, icon(LIB_KIND[it.kind] || 'report'), h('span', { text: [it.publisher, libDate(it.date) || 'Undated'].filter(Boolean).join(' · ') })),
        h('p', { class: 'lib__rowtitle', text: libTitle(it) }),
        snip.length ? h('p', { class: 'lib__snip' }, ...snip) : null,
        h('div', { class: 'lib__tags' },
          it.kind && it.kind !== 'collected' ? h('span', { class: `lib__kind lib__kind--${it.kind}`, text: it.kind_label }) : null,
          it.restored ? h('span', { class: 'lib__kind lib__kind--restored', text: 'Full text restored' }) : null,
          it.collection === 'HiC library' ? (it.projects && it.projects[0] ? h('span', { class: 'lib__tag', text: it.projects[0] }) : null)
            : (it.engagement && it.engagement_id !== st.engagement ? h('span', { class: 'lib__tag', text: it.engagement }) : null))));
    row.addEventListener('click', () => show(it, row));
    row.addEventListener('keydown', (ev) => {
      if (ev.target !== row) return;
      if (ev.key === 'Enter') { ev.preventDefault(); show(it, row); } else if (ev.key === ' ') { ev.preventDefault(); box.click(); } else if (ev.key === 'ArrowDown' || ev.key === 'ArrowUp') {
        ev.preventDefault();
        const next = ev.key === 'ArrowDown' ? row.nextElementSibling : row.previousElementSibling;
        if (next && next.classList.contains('lib__row') && st.items.has(next.dataset.id)) { next.focus(); show(st.items.get(next.dataset.id), next); }
      }
    });
    return row;
  };

  const KEYS = [['kind', 'Kind', (r) => r.label || r.value], ['collection', 'Collection', (r) => r.value],
    ['period', 'Period', (r) => r.label || r.value], ['pack', 'Data pack', (r) => libPack(r.value)], ['project', 'Project', (r) => r.value],
    ['engagement', 'Engagement', (r) => r.label || r.value], ['publisher', 'Publisher', (r) => (r.value === 'unknown' ? 'Unknown publisher' : r.value)]];
  const anyFilter = () => KEYS.some(([k]) => st[k]);
  const clearFilters = () => { KEYS.forEach(([k]) => { st[k] = ''; }); st.limit = 60; run(); };
  const drawFilters = (f) => {
    if (root._closeMenu) root._closeMenu();
    filters.replaceChildren(...[...KEYS.map(([k, label, fmt]) => ((f[k] && f[k].length) || st[k]
      ? libMenu(root, { label, rows: f[k] || [], value: st[k], fmt, onPick: (v) => { st[k] = v; st.limit = 60; run(); } }) : null)),
    anyFilter() ? h('button', { class: 'lib__reset', type: 'button', onclick: clearFilters }, 'Clear filters') : null].filter(Boolean));
  };

  const run = async () => {
    const mine = ++st.seq;
    const p = new URLSearchParams({ q: st.q, engagement: st.engagement, pack: st.pack, publisher: st.publisher, period: st.period,
      kind: st.kind, collection: st.collection, project: st.project, limit: String(st.limit) });
    let d;
    try { d = await api(`/api/library/search?${p}`); } catch {
      if (mine === st.seq) list.replaceChildren(h('div', { class: 'lib__none' }, h('p', { text: 'The library could not be searched just now.' })));
      return;
    }
    if (mine !== st.seq) return;
    drawFilters(d.facets || {});
    count.textContent = d.total === d.matched ? `${d.total} source${d.total === 1 ? '' : 's'}` : `${d.total} of ${d.matched} sources`;
    st.items = new Map(d.items.map((it) => [it.id, it]));
    st.total = d.total;
    const rows = d.items.map(rowEl);
    if (d.total > d.items.length) {
      rows.push(st.limit < 200
        ? h('button', { class: 'lib__more', type: 'button', onclick: () => { st.limit = Math.min(200, st.limit + 60); run(); } }, 'Show more')
        : h('p', { class: 'lib__none', text: 'Narrow the search or a filter to see the rest.' }));
    }
    list.replaceChildren(...(rows.length ? rows : [h('div', { class: 'lib__none' },
      h('p', { text: st.q || anyFilter() ? 'Nothing collected matches that.' : 'Nothing has been collected yet.' }),
      anyFilter() ? h('button', { class: 'lib__reset', type: 'button', onclick: clearFilters }, 'Clear filters') : null)]));
    syncPicked();
  };

  let timer = null;
  input.addEventListener('input', () => { st.q = input.value; st.limit = 60; clearTimeout(timer); timer = setTimeout(run, 120); });
  input.addEventListener('keydown', (ev) => {
    if (ev.key === 'ArrowDown') { const first = list.querySelector('.lib__row'); if (first) { ev.preventDefault(); first.focus(); } }
  });
  // (30 Nov) the system guide: IA Next Local's own documentation, on by default, one switch, shown and downloaded here
  const guide = h('div', { class: 'lib__guide', hidden: true });
  api('/api/system-guide').then((g) => {
    if (!g || !(g.chapters || []).length) return;
    const sw = h('input', { type: 'checkbox', class: 'lib__box', id: 'libGuideOn', checked: g.on ? '' : null });
    sw.checked = !!g.on;
    sw.addEventListener('change', async () => {
      try { await api('/api/system-guide', { method: 'POST', json: { on: sw.checked } }); toast(sw.checked ? 'Questions about how IA Next Local works are answered from its guide.' : 'The system guide is off: it is not used in answers.'); }
      catch { sw.checked = !sw.checked; toast('That could not be changed.'); }
    });
    const dl = h('button', { class: 'btn btn--quiet', type: 'button', title: 'Every chapter as a Markdown file, in one zip' }, icon('download', 'ic--sm'), h('span', { class: 'dl__word', text: 'Download all' }));
    dl.addEventListener('click', () => fetchDownload('/api/system-guide/download', 'Download all', dl, 'ia-next-local-system-guide.zip'));
    guide.replaceChildren(sw, h('label', { class: 'lib__guideword', for: 'libGuideOn', text: `System guide: how IA Next Local works (${g.chapters.length} chapters)` }),
      h('button', { class: 'btn btn--quiet', type: 'button', text: 'Show', onclick: () => { st.collection = st.collection === g.collection ? '' : g.collection; st.limit = 60; run(); } }),
      g.engagement_id ? h('button', { class: 'btn btn--quiet', type: 'button', text: 'Open', onclick: async () => { if (!S.engById.has(g.engagement_id)) await refreshEngagements(); setFocus(g.engagement_id); closeSheet(); } }) : null,
      dl);
    guide.hidden = false;
  }).catch(() => {});
  root.append(
    h('div', { class: 'lib__head' },
      h('div', { class: 'lib__bar' }, h('label', { class: 'lib__search' }, icon('search'), input), count),
      guide,
      filters),
    h('div', { class: 'lib__panes' }, h('div', { class: 'lib__results' }, selall, list, selbar), reader));
  empty();
  openSheet({ title: 'Library', size: 'library', body: root });
  run();
  setTimeout(() => input.focus(), 50);
}

async function openPanel(name) {
  if (name === 'library') { openLibrary(); return; }
  if (name === 'looks') { openLooks(); return; }            // (2 Dec) the Looks gallery: every deliverable's look
  if (name === 'history' || name === 'work') { openEngagement(null, name === 'history' ? 'chats' : 'work'); return; }
  if (name === 'updates') {
    const body = h('div');
    openSheet({ title: 'Since you last looked', sub: 'What finished, failed or changed while you were away.', body });
    paintUpdates(body);
    return;
  }
  const body = h('div', { class: 'panel' }, h('p', { class: 'panel__sub', text: 'Loading.' }));
  const titles = { memory: 'What I remember', schedules: 'Scheduled work', spend: 'Spend' };
  const subs = { memory: 'New conversations start with this. Forget anything, at any time.',
    schedules: 'Research and reminders that run on their own, in your time zone, when the computer is free.', spend: 'Every model runs on this computer, so nothing here is billed.' };
  openSheet({ title: titles[name] || name, sub: subs[name], body });
  try {
    if (name === 'memory') await paintMemory(body);
    else if (name === 'schedules') await paintSchedules(body);
    else if (name === 'spend') await paintSpend(body);
  } catch {
    body.replaceChildren(h('div', { class: 'empty' }, h('p', { text: 'This could not be loaded. Check that the service is running, then open it again.' })));
  }
}

function memoryEntries(text) {
  return String(text || '').split('\n- ').map((e) => e.trim()).filter((e) => e && !e.startsWith('#')).map((e) => e.replace(/^-\s*/, ''));
}

// The memory studio (29 Nov, memory plan approach 10): what IA Next remembers, in four tabs. Remembered is the ledger
// (the setting, what the person told it, what it noticed, what may be out of date) with "Add something", how long a
// suggestion waits, and export or import. Notes are the workspace's own notes. Voice holds the person's voice per
// audience (approach 7). History shows every change. One visual system with the other flyouts: pills, rows, no
// browser-default controls.
async function paintMemory(body) {
  const tabs = [['remembered', 'Remembered'], ['notes', 'Notes'], ['voice', 'Voice'], ['history', 'History']];
  let tab = (() => { try { return localStorage.getItem('ianext.memtab') || 'remembered'; } catch { return 'remembered'; } })();
  const pane = h('div', { class: 'memstudio__pane' });
  const bar = h('div', { class: 'seg memcard__seg memstudio__tabs', role: 'tablist' });
  const paintBar = () => bar.replaceChildren(...tabs.map(([k, label]) => h('button', { class: 'seg__b', type: 'button', role: 'tab',
    'aria-selected': String(k === tab), 'aria-checked': String(k === tab), text: label,
    onclick: () => { tab = k; try { localStorage.setItem('ianext.memtab', k); } catch { /* per-viewer convenience only */ } paintBar(); show(); } })));
  const show = async () => {
    pane.replaceChildren(h('p', { class: 'panel__sub', text: 'Loading.' }));
    try {
      if (tab === 'remembered') await paintRemembered(pane);
      else if (tab === 'notes') await paintNotes(pane);
      else if (tab === 'voice') await paintVoice(pane);
      else pane.replaceChildren(beliefHistory(), memoryHistory(pane));
    } catch { pane.replaceChildren(h('div', { class: 'empty' }, h('p', { text: 'This could not be loaded. Open it again.' }))); }
  };
  paintBar();
  body.replaceChildren(bar, pane);
  await show();
}

function pills(choices, value, onPick, label) {
  const seg = h('div', { class: 'seg memcard__seg', role: 'radiogroup', 'aria-label': label || '' });
  const paint = () => seg.replaceChildren(...choices.map(([v, text]) => h('button', { class: 'seg__b', type: 'button', role: 'radio',
    'aria-checked': String(v === value), text, onclick: async () => { if (v === value) return; try { await onPick(v); value = v; paint(); } catch { toast('That could not be changed. Try again.'); } } })));
  paint();
  return seg;
}

async function paintRemembered(pane) {
  const led = await api(`/api/memory/ledger?focus=${encodeURIComponent(S.focus || '')}`);
  // add something, in the person's words, where they say it applies
  const input = h('input', { class: 'profile__in', type: 'text', placeholder: 'Something to remember, in your words', 'aria-label': 'Something to remember', maxlength: '400' });
  const focusTitle = S.focus && S.engById.has(S.focus) ? S.engById.get(S.focus).title : '';
  const where = [['always|', 'Everything'], ...(S.focus ? [[`engagement|${S.focus}`, `Only ${focusTitle || 'this engagement'}`]] : []),
    ['kind|start_deck', 'Only decks'], ['kind|start_research_report', 'Only research reports'], ['kind|start_artifact', 'Only documents']];
  let at = 'always|';
  const add = async () => {
    const claim = input.value.trim();
    if (claim.length < 3) { input.focus(); return; }
    const [scope_kind, scope] = at.split('|');
    try { await api('/api/beliefs', { method: 'POST', json: { claim, scope_kind, scope, focus: S.focus || '' } }); toast('Kept, in your words.'); await paintRemembered(pane); }
    catch { toast('That could not be saved. Try again.'); }
  };
  input.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); add(); } });
  const addBox = h('div', { class: 'panel__group memstudio__add' }, h('h3', { class: 'panel__h', text: 'Add something' }), input,
    h('div', { class: 'memcard__acts' }, h('span', { class: 'memcard__ask', text: 'Applies to' }), pills(where, at, async (v) => { at = v; }, 'Where this applies'),
      h('button', { class: 'btn btn--accent memstudio__go', type: 'button', text: 'Remember this', onclick: add })));
  // how long a noticed suggestion waits, and taking memory along
  const fileIn = h('input', { type: 'file', accept: 'application/json,.json', class: 'memstudio__file', 'aria-label': 'Import memory' });
  fileIn.addEventListener('change', async () => {
    const f = fileIn.files && fileIn.files[0];
    if (!f) return;
    try {
      const data = JSON.parse(await f.text());
      const r = await api('/api/memory/import', { method: 'POST', json: data });
      toast(`Imported${r.beliefs ? `: ${plural(r.beliefs, 'memory', 'memories')}` : ''}.`);
      await paintRemembered(pane);
    } catch { toast('That file could not be imported.'); }
  });
  const exportIt = async () => {
    try {
      const data = await api('/api/memory/export');
      const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 1)], { type: 'application/json' }));
      const a = h('a', { href: url, download: `ia-next-memory-${new Date().toISOString().slice(0, 10)}.json` });
      document.body.append(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 2000);
    } catch { toast('The export could not be made. Try again.'); }
  };
  const settings = h('div', { class: 'panel__group memstudio__set' },
    h('div', { class: 'memcard__acts' }, h('span', { class: 'memcard__ask', text: 'Keep noticed suggestions for' }),
      pills([[30, '30 days'], [90, '90 days'], [0, 'Until I answer']], led.retention ?? 30, async (v) => { await api('/api/memory/retention', { method: 'POST', json: { days: v } }); }, 'Keep noticed suggestions for')),
    h('div', { class: 'memcard__acts' },
      h('button', { class: 'btn btn--quiet', type: 'button', text: 'Export my memory', onclick: exportIt }),
      h('button', { class: 'btn btn--quiet', type: 'button', text: 'Import', onclick: () => fileIn.click() }), fileIn));
  pane.replaceChildren(ledgerCard(led, { panel: true }), addBox, settings);
}

async function paintNotes(pane) {
  const q = new URLSearchParams({ engagement: S.focus || '', conversation: S.conv || '' });
  const m = await api(`/api/memory?${q}`);
  const focusTitle = S.focus && S.engById.has(S.focus) ? S.engById.get(S.focus).title : '';
  const tierRow = (n, keep) => {
    const row = h('div', { class: 'mem' }, h('p', { class: 'mem__text', text: n.text }),
      h('p', { class: 'mem__meta', text: P.ago ? P.ago(n.ts) : new Date(n.ts * 1000).toLocaleDateString() }));
    if (keep) row.append(h('button', { class: 'btn btn--quiet', type: 'button', onclick: async () => {
      try { await api(`/api/memory/notes/${n.id}/keep`, { method: 'POST' }); toast('Kept for all your work.'); await paintNotes(pane); }
      catch { toast('Could not keep that. Try again.'); }
    } }, 'Keep'));
    row.append(h('button', { class: 'btn btn--quiet', type: 'button', onclick: async () => {
      try { await api(`/api/memory/notes/${n.id}`, { method: 'DELETE' }); row.remove(); toast('Forgotten.'); }
      catch { toast('Could not forget that. Try again.'); }
    } }, 'Forget'));
    return row;
  };
  const fileRow = (raw) => {
    const e = P.memoryEntry(raw);
    const row = h('div', { class: 'mem' }, h('p', { class: 'mem__text', text: e.text }), h('p', { class: 'mem__meta', text: e.meta }));
    row.append(h('button', { class: 'btn btn--quiet', type: 'button', onclick: async () => {
      try { const r = await api('/api/memory/forget', { method: 'POST', json: { match: raw } }); row.remove(); toast(r.removed && r.removed.length > 1 ? `Forgot ${r.removed.length} entries.` : 'Forgotten.'); }
      catch { toast('Could not forget that. Try again.'); }
    } }, 'Forget'));
    return row;
  };
  const groups = [];
  if ((m.engagement_notes || []).length) groups.push(h('div', { class: 'panel__group' }, h('h3', { class: 'panel__h', text: focusTitle ? `For ${focusTitle}` : 'For this engagement' }), m.engagement_notes.map((n) => tierRow(n, false))));
  if ((m.conversation_notes || []).length) groups.push(h('div', { class: 'panel__group' }, h('h3', { class: 'panel__h', text: `For this conversation, kept ${m.scratch_days || 7} days` }), m.conversation_notes.map((n) => tierRow(n, true))));
  const work = memoryEntries(m.memory);
  if (work.length) groups.push(h('div', { class: 'panel__group' }, h('h3', { class: 'panel__h', text: 'Notes about your work' }), work.map(fileRow)));
  pane.replaceChildren(...(groups.length ? groups : [h('div', { class: 'empty' }, h('p', { text: 'No notes yet. Notes about your work (a transcript is ready, a web answer was kept) appear here.' }))]));
}

async function paintVoice(pane) {
  const r = await api('/api/voice');
  const card = (v) => {
    const el = h('div', { class: 'voice' });
    const paint = () => {
      const rules = h('ul', { class: 'voice__rules' }, (v.rules || []).map((x) => h('li', { text: x })));
      const acts = h('div', { class: 'memcard__acts' });
      if (v.status === 'draft') acts.append(h('button', { class: 'btn btn--accent', type: 'button', text: 'Use this voice', onclick: async () => {
        try { const res = await api(`/api/voice/${encodeURIComponent(v.id)}/approve`, { method: 'POST' }); v = { ...v, ...res.voice }; paint(); toast(`Your voice for ${v.audience} is on.`); } catch { toast('That could not be saved. Try again.'); }
      } }));
      const tryBox = h('div', { class: 'voice__try' });
      acts.append(h('button', { class: 'btn btn--quiet', type: 'button', text: 'Try it blind', onclick: () => {
        const ta = h('textarea', { class: 'profile__in', rows: 3, maxlength: 2000, placeholder: 'Paste a paragraph to rewrite for this audience' });
        tryBox.replaceChildren(ta, h('button', { class: 'btn btn--quiet', type: 'button', text: 'Rewrite it two ways', onclick: async (e) => {
          e.target.disabled = true;
          try {
            const pr = await api(`/api/voice/${encodeURIComponent(v.id)}/compare`, { method: 'POST', json: { text: ta.value } });
            tryBox.replaceChildren(h('div', { class: 'ledger__pair' }, ['a', 'b'].map((k) => h('div', { class: 'ledger__ans', 'data-k': k },
              h('span', { class: 'ledger__ansk', text: k.toUpperCase() }), h('p', { text: pr[k] }),
              h('button', { class: 'btn btn--quiet', type: 'button', text: 'This one sounds like me', onclick: async () => {
                try {
                  const res = await api(`/api/personalization/pairs/${encodeURIComponent(pr.id)}`, { method: 'POST', json: { pick: k } });
                  tryBox.querySelectorAll('.ledger__ans').forEach((x) => {
                    x.classList.toggle('ledger__ans--picked', x.dataset.k === k);
                    x.querySelector('.ledger__ansk').textContent = x.dataset.k === res.personal ? 'With your voice' : 'Without it';
                    x.querySelector('button')?.remove();
                  });
                } catch { toast('That could not be saved. Try again.'); }
              } })))));
          } catch (err) { toast((err && err.message) || 'That could not be rewritten. Try again.'); e.target.disabled = false; }
        } }));
        ta.focus();
      } }));
      acts.append(h('button', { class: 'btn btn--quiet memcard__no', type: 'button', text: 'Retire', onclick: async () => {
        try { await api(`/api/voice/${encodeURIComponent(v.id)}/retire`, { method: 'POST' }); el.remove(); toast('Retired.'); } catch { toast('That could not be changed. Try again.'); }
      } }));
      el.replaceChildren(h('div', { class: 'memcard__head' }, h('span', { class: 'memcard__k', text: `For ${v.audience}` }),
        h('span', { class: 'memcard__why', text: v.status === 'draft' ? 'Draft: read it, then use it' : 'On: used for work for this audience' })), rules, acts, tryBox);
    };
    paint();
    return el;
  };
  const aud = h('input', { class: 'profile__in', type: 'text', placeholder: 'Who it is for (the board, first-year students, everyone)', 'aria-label': 'Audience', maxlength: '80' });
  const ps = [0, 1, 2].map((i) => h('textarea', { class: 'profile__in', rows: 3, maxlength: 4000, placeholder: i ? 'Another passage (optional)' : 'A passage you wrote for them, 40 words or more', 'aria-label': `Passage ${i + 1}` }));
  const make = h('button', { class: 'btn btn--accent', type: 'button', text: 'Read my voice', onclick: async () => {
    make.disabled = true;
    try { await api('/api/voice', { method: 'POST', json: { audience: aud.value, passages: ps.map((t) => t.value) } }); toast('Read. Check the rules, then use it.'); await paintVoice(pane); }
    catch (e) { toast((e && e.message) || 'That could not be read. Try again.'); make.disabled = false; }
  } });
  pane.replaceChildren(
    ...((r.voices || []).length ? r.voices.map(card) : [h('p', { class: 'panel__sub', text: 'No voice yet. Give me a few passages you wrote for one audience; I describe how you write for them, and once you say so, work for that audience is written that way.' })]),
    h('details', { class: 'details panel__group memstudio__add', open: (r.voices || []).length ? null : true }, h('summary', { text: 'Add a voice' }), aud, ...ps, h('div', null, make)));
}

function beliefHistory() {
  const box = h('div', { class: 'panel__group' }, h('h3', { class: 'panel__h', text: 'What changed' }), h('p', { class: 'panel__sub', text: 'Loading.' }));
  api('/api/beliefs-history').then((r) => {
    const rows = (r.history || []).map((x) => h('div', { class: 'mem' },
      h('p', { class: 'mem__text', text: x.status === 'retracted' ? 'Forgotten at your request' : x.status === 'stale' ? `May be out of date: ${x.claim}`
        : x.replaced_by ? (x.replaced_by.claim === x.claim ? `${x.claim}: now for ${x.replaced_by.scope_label} (was ${x.scope_label})` : `"${x.claim}" became "${x.replaced_by.claim}"`) : x.claim }),
      h('p', { class: 'mem__meta', text: [x.why, P.ago ? P.ago(x.when) : new Date(x.when * 1000).toLocaleString()].filter(Boolean).join(' · ') })));
    box.replaceChildren(h('h3', { class: 'panel__h', text: 'What changed' }), ...(rows.length ? rows : [h('p', { class: 'mem__meta', text: 'Nothing has changed yet.' })]));
  }).catch(() => box.replaceChildren(h('p', { class: 'mem__meta', text: 'History could not be loaded.' })));
  return box;
}

// Every change to memory, with who made it and why; any one can be restored (harness WS-H11, 26 Nov)
function memoryHistory(body) {
  const list = h('div', { class: 'memhist' });
  const box = h('details', { class: 'details panel__group' }, h('summary', { text: 'Memory file versions' }), list);
  box.addEventListener('toggle', async () => {
    if (!box.open || list.dataset.loaded) return;
    list.dataset.loaded = '1';
    let rows = [];
    try {
      const [u, m] = await Promise.all([api('/api/memory/versions?name=USER.md&limit=10'), api('/api/memory/versions?name=MEMORY.md&limit=10')]);
      rows = [...(u.versions || []).map((v) => ({ ...v, file: 'About you' })), ...(m.versions || []).map((v) => ({ ...v, file: 'Notes about your work' }))]
        .sort((a, b) => b.ts - a.ts).slice(0, 12);
    } catch { /* shown as empty */ }
    list.replaceChildren(...(rows.length ? rows.map((v) => {
      const row = h('div', { class: 'mem' },
        h('p', { class: 'mem__text', text: `${v.file}: ${v.reason}` }),
        h('p', { class: 'mem__meta', text: [v.author, P.ago ? P.ago(v.ts) : new Date(v.ts * 1000).toLocaleString()].filter(Boolean).join(' · ') }));
      row.append(h('button', { class: 'btn', type: 'button', onclick: async () => {
        try {
          await api('/api/memory/rollback', { method: 'POST', json: { version: v.id } });
          toast('Restored. New conversations will use it.');
        } catch { toast('Could not restore that version.'); }
      } }, 'Restore'));
      return row;
    }) : [h('p', { class: 'mem__meta', text: 'No changes yet.' })]));
  });
  return box;
}

// ---- Scheduled work (29 Nov 2026, plans/schedule-2026-11-29/SCHEDULE-PLAN.md) ---------------------------------------------
// One panel: what is using the computer now (the governor's reading), the schedules with their next run in local time
// and how each last run ended, a form for a new one, and the settings (sleep window, idle-only, GPU limits, missed
// runs, night depth, notifications, keeping the computer awake). Detail on demand: history and settings stay closed.
const RUN_WORDS = { queued: 'Waiting to start', deferred: 'Waiting', running: 'Running', done: 'Finished', nothing_new: 'Nothing new',
  failed: 'Did not finish', needs_ok: 'Needs your OK', stopped: 'Stopped', skipped: 'Skipped' };
const KIND_WORDS = { research_refresh: 'Research refresh', topic_watch: 'Topic research', listening_refresh: 'Reddit listening', reminder: 'Reminder' };
let schedTimer = null;

function schedPills(choices, value, onPick, opts = {}) {
  const seg = h('div', { class: 'seg memcard__seg sched__pills', role: opts.multi ? 'group' : 'radiogroup', 'aria-label': opts.label || '' });
  let cur = opts.multi ? new Set(value || []) : value;
  const paint = () => seg.replaceChildren(...choices.map(([v, label]) => h('button', { class: 'seg__b', type: 'button',
    role: opts.multi ? 'checkbox' : 'radio', 'aria-checked': String(opts.multi ? cur.has(v) : v === cur), text: label,
    onclick: async () => {
      try {
        if (opts.multi) { if (cur.has(v)) cur.delete(v); else cur.add(v); await onPick([...cur]); }
        else { if (v === cur) return; await onPick(v); cur = v; }
        paint();
      } catch (e) { toast((e && e.message) || 'That could not be changed. Try again.'); }
    } })));
  paint();
  return seg;
}

function schedSwitch(on, onFlip, label) {
  const b = h('button', { class: 'switch', type: 'button', role: 'switch', 'aria-checked': String(!!on), 'aria-label': label,
    onclick: async () => { const next = b.getAttribute('aria-checked') !== 'true'; try { await onFlip(next); b.setAttribute('aria-checked', String(next)); } catch (e) { toast((e && e.message) || 'That could not be changed.'); } } }, h('i'));
  return h('label', { class: 'sched__switch' }, b, h('span', { text: label }));
}

function resourceStrip(res) {
  if (!res) return h('p', { class: 'panel__sub', text: 'The computer could not be read just now.' });
  const r = res.readings || {};
  const g = r.gpu;
  const rows = [];
  if (g) {
    const top = (g.top || []).filter((p) => (p.pct || 0) >= 5).slice(0, 3).map((p) => `${p.name} ${Math.round(p.pct)}%`).join(', ');
    rows.push(['GPU', `${Math.round(g.util_pct ?? 0)}% busy, ${Math.round(g.temp_c ?? 0)} C, ${((g.mem_used_mb || 0) / 1024).toFixed(1)} of ${((g.mem_total_mb || 0) / 1024).toFixed(0)} GB${top ? ` (${top})` : ''}${g.on_battery ? ', on battery' : ''}`]);
  }
  if (r.cpu_pct != null) rows.push(['CPU', `${r.cpu_pct}% busy (inside IA Next's container)`]);
  rows.push(['IA Next', (r.ia_work || []).length ? r.ia_work.map((w) => w.what).join('; ') : 'nothing running']);
  if (r.picture_queue != null) rows.push(['Pictures', r.picture_queue ? `${r.picture_queue} queued` : 'idle']);
  if ((r.ollama || []).length) rows.push(['Models loaded', r.ollama.map((m) => `${m.name} (${m.vram_gb} GB)`).join(', ')]);
  const sl = res.sleep || {};
  const clock = (hm) => { const [hh, mm] = String(hm || '0:0').split(':').map(Number); return `${(hh % 12) || 12}:${String(mm).padStart(2, '0')} ${hh < 12 ? 'AM' : 'PM'}`; };
  rows.push(['Sleep window', `${clock(sl.start)} to ${clock(sl.end)} (${sl.tz})${sl.inside ? ', now' : ''}`]);
  const aw = res.awake_helper;                       // (29 Nov) the host keep-awake helper's own report
  rows.push(['Keep awake', aw ? (aw.held ? 'holding the computer awake for scheduled work' : 'ready; nothing scheduled is due') : 'the helper is not running']);
  return h('div', { class: `sched__res${res.clear ? ' sched__res--clear' : ''}` },
    h('p', { class: 'sched__resh' }, h('span', { class: `dot dot--${res.clear ? 'done' : 'ask'}`, 'aria-hidden': 'true' }),
      h('span', { text: res.clear ? 'Clear: a scheduled run could start now' : `A scheduled run would wait: ${res.reasons[0]}` })),
    res.reasons.length > 1 ? h('p', { class: 'sched__resmore', text: `Also: ${res.reasons.slice(1).join('; ')}` }) : null,
    h('dl', { class: 'ledger__dl' }, rows.flatMap(([k, v]) => [h('dt', { text: k }), h('dd', { text: v })])),
    (res.missing || []).length ? h('p', { class: 'sched__resmore', text: `Not visible: ${res.missing.join('; ')}` }) : null);
}

function runLine(run) {
  if (!run) return 'Not run yet';
  const when = run.finished || run.started || run.due;
  const at = when ? new Date(when * 1000).toLocaleString(undefined, { weekday: 'short', hour: 'numeric', minute: '2-digit' }) : '';
  const o = run.outcome || {};
  const extra = run.status === 'done' && o.new_sources != null ? `, ${plural(o.new_sources, 'new source')}` : run.reason ? `: ${run.reason}` : '';
  const themes = (o.themes || []).length ? `; themes: ${o.themes.slice(0, 3).join(', ')}` : '';        // (29 Nov, owner)
  return `${RUN_WORDS[run.status] || run.status}${at ? ` (${at})` : ''}${extra}${themes}`;
}

function scheduleRow(sv, body) {
  const el = h('div', { class: `schedcard schedcard--${sv.status}` });
  const paint = () => {
    const pend = sv.pending;
    const hist = h('div', { class: 'sched__hist' });
    const histBox = h('details', { class: 'ledger__ws' }, h('summary', { text: 'History' }), hist);
    histBox.addEventListener('toggle', async () => {
      if (!histBox.open || hist.dataset.loaded) return;
      hist.dataset.loaded = '1';
      try {
        const r = await api(`/api/schedules/${encodeURIComponent(sv.id)}`);
        hist.replaceChildren(...((r.runs || []).length ? r.runs.map((run) => h('div', { class: 'sched__run' },
          h('span', { class: `dot dot--${['done', 'nothing_new'].includes(run.status) ? 'done' : ['failed', 'skipped', 'stopped'].includes(run.status) ? 'failed' : 'ask'}`, 'aria-hidden': 'true' }),
          h('span', { text: runLine(run) }),
          run.task_id ? h('button', { class: 'btn btn--quiet', type: 'button', text: 'Open', onclick: () => { closeSheet(); openTask(run.task_id); } }) : null))
          : [h('p', { class: 'mem__meta', text: 'No runs yet.' })]));
      } catch { hist.replaceChildren(h('p', { class: 'mem__meta', text: 'History could not be loaded.' })); }
    });
    const act = async (a) => {
      try {
        const r = await api(`/api/schedules/${encodeURIComponent(sv.id)}/${a}`, { method: 'POST' });
        if (a === 'delete') { el.remove(); toast('Deleted.'); return; }
        sv = r.schedule || sv; paint();
        toast(a === 'run' ? 'Started now.' : a === 'pause' ? 'Paused.' : 'Resumed.');
      } catch (e) { toast((e && e.message) || 'That could not be done. Try again.'); }
    };
    const acts = h('div', { class: 'memcard__acts' },
      h('button', { class: 'btn btn--quiet', type: 'button', text: sv.status === 'done' ? 'Run again' : 'Run now', onclick: () => act('run') }),
      sv.status === 'done' ? null : h('button', { class: 'btn btn--quiet', type: 'button', text: sv.status === 'active' ? 'Pause' : 'Resume', onclick: () => act(sv.status === 'active' ? 'pause' : 'resume') }),
      h('button', { class: 'btn btn--quiet memcard__no', type: 'button', text: 'Delete', onclick: (ev) => {
        const b = ev.target;
        if (b.dataset.sure) { act('delete'); return; }
        b.dataset.sure = '1'; b.textContent = 'Delete it?';
        setTimeout(() => { if (b.isConnected) { delete b.dataset.sure; b.textContent = 'Delete'; } }, 4000);
      } }));
    el.replaceChildren(
      h('div', { class: 'memcard__head' }, h('span', { class: 'memcard__k', text: KIND_WORDS[sv.kind] || 'Scheduled' }),
        h('span', { class: 'memcard__why', text: sv.status === 'active' ? (sv.next_local ? `Next: ${sv.next_local}` : '') : sv.status === 'paused' ? 'Paused' : 'Finished' })),
      h('p', { class: 'memcard__claim', text: sv.title }),
      h('p', { class: 'sched__when', text: sv.when }),
      h('p', { class: 'sched__last', text: pend ? `${RUN_WORDS[pend.status] || pend.status}${pend.reason ? `: ${pend.reason}` : ''}` : `Last: ${runLine(sv.last_run)}` }),
      acts, histBox);
  };
  paint();
  return el;
}

function newScheduleForm(body, settings) {
  const st = { kind: 'topic_watch', freq: 'weekly', days: [0], every: 6, asleep: true, eid: S.focus || '' };
  const box = h('div', { class: 'sched__form' });
  const topic = h('input', { class: 'profile__in', type: 'text', placeholder: 'What to research (for example: retail AI news)', maxlength: '160', 'aria-label': 'Subject' });
  const text = h('input', { class: 'profile__in', type: 'text', placeholder: 'What to remind you of', maxlength: '200', 'aria-label': 'Reminder' });
  const time = h('input', { class: 'profile__in sched__time', type: 'text', value: '1:00 AM', 'aria-label': 'Time', maxlength: '10' });
  const date = h('input', { class: 'profile__in sched__time', type: 'text', value: new Date(Date.now() + 86400000).toISOString().slice(0, 10), 'aria-label': 'Date', maxlength: '10' });
  const engs = (S.engs || []).filter((e) => !e.hidden).slice(0, 8);
  const paint = () => {
    const parts = [h('div', { class: 'memcard__acts' }, h('span', { class: 'memcard__ask', text: 'What' }),
      schedPills([['topic_watch', 'Research a subject'], ['research_refresh', 'Refresh an engagement'], ['listening_refresh', 'Reddit listening'], ['reminder', 'Reminder']],
        st.kind, async (v) => { st.kind = v; paint(); }, { label: 'What' }))];
    if (st.kind === 'topic_watch') parts.push(topic);
    if (st.kind === 'reminder') parts.push(text);
    if (st.kind === 'research_refresh' || st.kind === 'listening_refresh') {
      parts.push(engs.length ? h('div', { class: 'memcard__acts' }, h('span', { class: 'memcard__ask', text: 'Engagement' }),
        schedPills(engs.map((e) => [e.id, e.title.length > 34 ? `${e.title.slice(0, 33)}…` : e.title]), st.eid, async (v) => { st.eid = v; }, { label: 'Engagement' }))
        : h('p', { class: 'mem__meta', text: 'No engagement to refresh yet.' }));
    }
    parts.push(h('div', { class: 'memcard__acts' }, h('span', { class: 'memcard__ask', text: 'How often' }),
      schedPills([['once', 'Once'], ['daily', 'Every day'], ['weekdays', 'Weekdays'], ['weekly', 'Weekly'], ['monthly', 'Monthly'], ['hours', 'Every few hours']],
        st.freq, async (v) => { st.freq = v; paint(); }, { label: 'How often' })));
    if (st.freq === 'weekly') parts.push(h('div', { class: 'memcard__acts' }, h('span', { class: 'memcard__ask', text: 'On' }),
      schedPills(['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'].map((d, i) => [i, d]), st.days, async (v) => { st.days = v.length ? v : [0]; }, { multi: true, label: 'Days' })));
    if (st.freq === 'hours') parts.push(h('div', { class: 'memcard__acts' }, h('span', { class: 'memcard__ask', text: 'Every' }),
      schedPills([[1, '1 hour'], [3, '3 hours'], [6, '6 hours'], [12, '12 hours']], st.every, async (v) => { st.every = v; }, { label: 'Every' })));
    if (st.freq !== 'hours') parts.push(h('div', { class: 'memcard__acts' }, h('span', { class: 'memcard__ask', text: 'At' }), time,
      st.freq === 'once' ? date : null));
    if (st.kind !== 'reminder') parts.push(schedSwitch(st.asleep, async (v) => { st.asleep = v; }, 'Only while I sleep (keeps it inside the sleep window)'));
    parts.push(h('div', null, h('button', { class: 'btn btn--accent', type: 'button', text: 'Schedule it', onclick: async () => {
      const rule = { freq: st.freq, time: time.value.trim() };
      if (st.freq === 'weekly') rule.days = st.days;
      if (st.freq === 'hours') { rule.every = st.every; delete rule.time; }
      if (st.freq === 'monthly') rule.day = 1;
      if (st.freq === 'once') rule.date = date.value.trim();
      const args = st.kind === 'topic_watch' ? { topic: topic.value.trim(), packs: selectedPacks() } : st.kind === 'reminder' ? { text: text.value.trim() } : {};
      try {
        const r = await api('/api/schedules', { method: 'POST', json: { kind: st.kind, rule, args, asleep: st.kind !== 'reminder' && st.asleep,
          engagement_id: st.eid, tz: Intl.DateTimeFormat().resolvedOptions().timeZone } });
        toast(`Scheduled. Next: ${r.schedule.next_local}`);
        await paintSchedules(body);
      } catch (e) { toast((e && e.message) || 'That could not be scheduled.'); }
    } })));
    box.replaceChildren(...parts);
  };
  paint();
  return box;
}

function scheduleSettings(st, body) {
  const save = (changes) => api('/api/schedules/settings', { method: 'POST', json: changes });
  const clock12 = (hm) => { const [hh, mm] = String(hm || '0:0').split(':').map(Number); return `${(hh % 12) || 12}:${String(mm).padStart(2, '0')} ${hh < 12 ? 'AM' : 'PM'}`; };
  const start = h('input', { class: 'profile__in sched__time', type: 'text', value: clock12(st.sleep_start), 'aria-label': 'Sleep window starts', maxlength: '10' });
  const end = h('input', { class: 'profile__in sched__time', type: 'text', value: clock12(st.sleep_end), 'aria-label': 'Sleep window ends', maxlength: '10' });
  const saveWindow = async () => { try { await save({ sleep_start: start.value, sleep_end: end.value }); toast('Sleep window saved.'); } catch (e) { toast((e && e.message) || 'That time could not be read.'); } };
  start.addEventListener('change', saveWindow); end.addEventListener('change', saveWindow);
  const helper = h('p', { class: 'mem__meta' });
  const cmdEl = h('code', { class: 'sched__cmd', text: 'Loading the command.' });
  let cmd = '';
  api('/api/schedules/resources').then((res) => {
    cmd = res.helper_command || cmd;
    setText(cmdEl, cmd);
    setText(helper, res.readings && res.readings.gpu
      ? `The helpers are running: the GPU probe's reading is ${res.readings.gpu.age_s || 0} s old. Run the command again only to change the wake time; it is safe to repeat.`
      : 'The GPU probe is not running, so IA Next cannot see the GPU. Run the command once in any PowerShell window.');
  }).catch(() => {});
  return h('div', { class: 'sched__settings' },
    h('div', { class: 'memcard__acts' }, h('span', { class: 'memcard__ask', text: 'Sleep window' }), start, h('span', { class: 'memcard__ask', text: 'to' }), end,
      h('span', { class: 'mem__meta', text: st.tz })),
    schedSwitch(st.idle_only, (v) => save({ idle_only: v }), `Run heavy work only when I have not sent a message for ${st.active_minutes} minutes`),
    h('div', { class: 'memcard__acts' }, h('span', { class: 'memcard__ask', text: 'Wait while the GPU is busier than' }),
      schedPills([[40, '40%'], [60, '60%'], [80, '80%'], [95, '95%']], st.gpu_busy_pct, (v) => save({ gpu_busy_pct: v }))),
    h('div', { class: 'memcard__acts' }, h('span', { class: 'memcard__ask', text: 'or hotter than' }),
      schedPills([[80, '80 C'], [85, '85 C'], [90, '90 C']], st.gpu_temp_c, (v) => save({ gpu_temp_c: v }))),
    h('div', { class: 'memcard__acts' }, h('span', { class: 'memcard__ask', text: 'A run missed while the computer was off' }),
      schedPills([['next_window', 'Runs in the next sleep window'], ['once', 'Runs once when it can'], ['skip', 'Is skipped']], st.catch_up, (v) => save({ catch_up: v }))),
    h('div', { class: 'memcard__acts' }, h('span', { class: 'memcard__ask', text: 'Night research depth' }),
      schedPills([['fast', 'Fast'], ['deep', 'Deep']], st.night_depth, (v) => save({ night_depth: v }))),
    schedSwitch(st.notify_browser, async (v) => {
      if (v && 'Notification' in window && Notification.permission !== 'granted') {
        const p = await Notification.requestPermission();
        if (p !== 'granted') throw new Error('The browser did not allow notifications.');
      }
      await save({ notify_browser: v });
    }, 'Show a browser notification when scheduled work finishes'),
    schedSwitch(st.quiet_notices_at_night, (v) => save({ quiet_notices_at_night: v }), 'Hold notifications until morning during the sleep window'),
    schedSwitch(st.run_on_battery, (v) => save({ run_on_battery: v }), 'Run heavy work on battery'),
    h('div', { class: 'sched__helper' }, h('p', { class: 'sched__when', text: 'Night runs need the computer awake. A small helper on this computer reads the GPU and keeps it awake only while a scheduled run is due or running, on power only. Register it once:' }),
      h('div', { class: 'memcard__acts' }, cmdEl,
        h('button', { class: 'btn btn--quiet', type: 'button', text: 'Copy', onclick: async () => { try { await navigator.clipboard.writeText(cmd); toast('Copied.'); } catch { toast('Select the command and copy it.'); } } })),
      helper));
}

async function paintSchedules(body) {
  clearInterval(schedTimer);
  const [r, res] = await Promise.all([api('/api/schedules'), api('/api/schedules/resources').catch(() => null)]);
  const list = (r.schedules || []).filter((x) => x.status !== 'deleted');
  const strip = h('div', { class: 'sched__strip' }, resourceStrip(res));
  const parts = [strip];
  parts.push(list.length ? h('div', { class: 'sched__list' }, list.map((sv) => scheduleRow(sv, body)))
    : h('div', { class: 'empty' }, h('p', { text: 'Nothing scheduled yet. Schedule research below, or ask in the conversation: "every Monday at 2am research retail AI news while I sleep".' })));
  parts.push(h('details', { class: 'ledger__ws sched__new', open: list.length ? null : true }, h('summary', { text: 'New schedule' }), newScheduleForm(body, r.settings)));
  parts.push(h('details', { class: 'ledger__ws' }, h('summary', { text: 'Settings' }), scheduleSettings(r.settings || {}, body)));
  parts.push(learningEl());
  body.replaceChildren(h('div', { class: 'sched__panel' }, ...parts));
  schedTimer = setInterval(async () => {                     // the live strip, while the panel is open
    if (!strip.isConnected) { clearInterval(schedTimer); return; }
    try { strip.replaceChildren(resourceStrip(await api('/api/schedules/resources'))); } catch { /* keeps the last reading */ }
  }, 15000);
}

// (29 Nov) What the system does on its own while idle, and what it has learned from its repairs: each lesson with its
// measured effect, kept only while the flags fall (lessons.py). Detail on demand: one summary line, rows inside.
const LESSON_WORDS = { trying: 'Measuring', kept: 'Kept: it helps', retired: 'Retired: it did not help', off: 'Off' };
function learningEl() {
  const box = h('div', { class: 'learn' }, h('p', { class: 'muted', text: 'Loading.' }));
  const el = h('details', { class: 'ledger__ws' }, h('summary', { text: 'Learning on its own' }), box);
  Promise.all([api('/api/lessons'), api('/api/schedules/idle').catch(() => null), api('/api/skills/changes').catch(() => null)]).then(([L, idle, C]) => {
    const rows = [];
    const rep = idle && idle.results && idle.results['report repairs'];
    if (idle && idle.ts) {
      const when = new Date(idle.ts * 1000).toLocaleString([], { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
      const okN = Object.values(idle.steps || {}).filter((x) => x === 'ok').length, all = Object.keys(idle.steps || {}).length;
      rows.push(h('p', { class: 'learn__line', text: `Last idle pass ${when}: ${okN} of ${all} steps ran${rep ? `; looked at ${plural(rep.looked || 0, 'report')}, fixed ${plural(rep.fixed || 0, 'point')}` : ''}.` }));
    }
    const ls = L.lessons || [];
    if (!ls.length) rows.push(h('p', { class: 'muted', text: 'No lessons yet. Each repair of a finished report becomes one, and the writer is shown it on later reports.' }));
    ls.forEach((l) => {
      const nums = l.baseline != null ? (l.measured != null ? `${l.baseline} per report before, ${l.measured} with it` : `${l.baseline} per report before; ${l.with_n} of ${l.needed} reports written with it so far`) : '';
      const on = l.status === 'trying' || l.status === 'kept';
      const ex = (l.recent || [])[0];
      rows.push(h('div', { class: 'learn__item' },
        h('div', { class: 'learn__head' }, h('b', { text: l.name }), h('span', { class: `pill pill--${l.status === 'kept' ? 'done' : 'waiting'}`, text: LESSON_WORDS[l.status] || l.status })),
        nums ? h('p', { class: 'learn__nums', text: nums }) : null,
        l.why ? h('p', { class: 'muted', text: l.why }) : null,
        ex ? h('details', { class: 'learn__ex' }, h('summary', { text: `${plural(l.examples, 'worked example')}` }),
          h('p', { class: 'learn__before', text: ex.before }), ex.after ? h('p', { class: 'learn__after', text: ex.after }) : null,
          ex.quote ? h('p', { class: 'learn__quote', text: ex.quote.replace(/^> /, '') }) : null) : null,
        h('button', { class: 'btn btn--quiet', type: 'button', text: on ? 'Turn off' : 'Turn on', onclick: async (ev) => {
          ev.target.disabled = true;
          try { await api(`/api/lessons/${encodeURIComponent(l.rule)}/${encodeURIComponent(l.kind)}/${on ? 'off' : 'on'}`, { method: 'POST' }); el.replaceWith(learningEl()); }
          catch { ev.target.disabled = false; toast('That could not be changed.'); }
        } })));
    });
    rows.push(...instructionRows(C, () => el.replaceWith(learningEl())));
    box.replaceChildren(...rows);
  }).catch(() => box.replaceChildren(h('p', { class: 'muted', text: 'What it has learned could not be read.' })));
  return el;
}

// (29 Nov) New versions of a specialist's instructions, drafted when a lesson or a repeated failure shows the instructions
// themselves need changing: tested on past reports while the computer is free, then tried on one report in three, kept
// only when those reports are no worse. Each row says where it stands, what it changes, and offers Roll back or Stop.
function instructionRows(C, repaint) {
  const out = [h('h4', { class: 'learn__sub', text: 'Instructions' })];
  const list = (C && C.changes) || [];
  if (!list.length) {
    out.push(h('p', { class: 'muted', text: 'No instruction changes yet. When a lesson does not reduce a problem, new instructions are drafted, tested on past work while the computer is free, and tried on one report in three before they are kept.' }));
    return out;
  }
  const act = async (url, done) => {
    try { await api(url, { method: 'POST' }); toast(done); repaint(); } catch (e) { toast((e && e.message) || 'That could not be changed.'); }
  };
  list.forEach((c) => {
    const when = new Date(c.created * 1000).toLocaleString([], { day: 'numeric', month: 'short' });
    const test = c.test && c.cases ? `Tested on ${plural(c.cases, 'piece', 'pieces')} of past work: ${c.test.passed ? `better by ${c.test.mean_gain}, above noise of ${c.test.noise_band}` : `did not score better (${c.test.mean_gain >= 0 ? '+' : ''}${c.test.mean_gain})`}.` : '';
    const changed = (c.added || []).length || (c.dropped || []).length
      ? h('details', { class: 'learn__ex' }, h('summary', { text: 'What changes' }),
        ...(c.added || []).map((x) => h('p', { class: 'learn__after', text: `+ ${x}` })),
        ...(c.dropped || []).map((x) => h('p', { class: 'learn__before', text: x })))
      : null;
    const pill = c.status === 'active' ? 'done' : 'waiting';
    out.push(h('div', { class: 'learn__item' },
      h('div', { class: 'learn__head' }, h('b', { text: `${c.name[0].toUpperCase()}${c.name.slice(1)}, version ${c.version}` }), h('span', { class: `pill pill--${pill}`, text: c.state })),
      h('p', { class: 'muted', text: `Drafted ${when}: ${c.reason.replace(/;\s*tasks:.*$/, '')}` }),
      test ? h('p', { class: 'learn__nums', text: test }) : null,
      changed,
      c.can_roll_back ? h('button', { class: 'btn btn--quiet', type: 'button', text: 'Roll back', onclick: () => act(`/api/skills/versions/${encodeURIComponent(c.id)}/rollback`, 'The version before is back in use.') }) : null,
      c.can_stop ? h('button', { class: 'btn btn--quiet', type: 'button', text: 'Stop', onclick: () => act(`/api/skills/versions/${encodeURIComponent(c.id)}/stop`, 'Stopped. The version in use stays.') }) : null));
  });
  return out;
}

// A schedule made in plain words, in the conversation (29 Nov)
function scheduleCard(sv) {
  const el = h('div', { class: 'memcard memcard--kept' },
    h('div', { class: 'memcard__head' }, h('span', { class: 'memcard__k', text: KIND_WORDS[sv.kind] ? `Scheduled · ${KIND_WORDS[sv.kind]}` : 'Scheduled' }),
      h('span', { class: 'memcard__why', text: sv.next_local ? `Next: ${sv.next_local}` : '' })),
    h('p', { class: 'memcard__claim', text: sv.title }),
    h('p', { class: 'sched__when', text: sv.when }),
    h('div', { class: 'memcard__acts' },
      h('button', { class: 'btn btn--quiet', type: 'button', text: 'Scheduled work', onclick: () => openPanel('schedules') }),
      h('button', { class: 'btn btn--quiet memcard__no', type: 'button', text: 'Turn it off', onclick: async () => {
        try { await api(`/api/schedules/${encodeURIComponent(sv.id)}/pause`, { method: 'POST' }); el.replaceWith(h('p', { class: 'memcard__done', text: 'Paused. Resume it under Scheduled work.' })); }
        catch { toast('That could not be changed. Try again.'); }
      } })));
  return el;
}

// A finished scheduled run (the study's completion queue): a toast, and a browser notification when allowed
async function scheduleNoticeShown(e) {
  const d = e.data || {};
  try {
    const r = await api(`/api/schedules/notices?after=${Math.max(0, (d.id || 1) - 1)}`);
    const n = (r.notices || []).find((x) => x.id === d.id) || { title: d.title, body: '', task_id: d.task_id };
    toast(n.title, n.task_id ? { label: 'Open', run: () => openTask(n.task_id) } : { label: 'Scheduled work', run: () => openPanel('schedules') });
    if (r.notify_browser && !r.quiet && 'Notification' in window && Notification.permission === 'granted' && document.visibilityState !== 'visible') {
      const note = new Notification(n.title, { body: n.body || '', tag: `ianext-${n.id}` });
      note.onclick = () => { window.focus(); if (n.task_id) openTask(n.task_id); };
    }
  } catch { toast(d.title || 'Scheduled work finished'); }
}

// The schedules run in the person's time zone: the page tells the server which one this computer uses
async function syncScheduleTz() {
  try {
    const tz = Intl.DateTimeFormat().resolvedOptions().timeZone;
    const st = await api('/api/schedules/settings');
    if (tz && st.tz !== tz) await api('/api/schedules/settings', { method: 'POST', json: { tz } });
  } catch { /* the next load tries again */ }
}

async function paintSpend(body) {
  const s = await api('/api/spend');
  S.spend = s;
  const max = Math.max(0.0001, ...(s.by_model_7d || []).map((m) => m.usd || 0));
  body.replaceChildren(
    h('div', { class: 'figures' },
      h('div', { class: 'figure' }, h('p', { class: 'figure__label', text: 'Today' }), h('p', { class: 'figure__value', text: P.usd(s.today_usd) }), h('p', { class: 'figure__note', text: plural(s.today_calls, 'model call') })),
      h('div', { class: 'figure' }, h('p', { class: 'figure__label', text: 'Last 7 days' }), h('p', { class: 'figure__value', text: P.usd(s.week_usd) }), h('p', { class: 'figure__note', text: plural(s.week_calls, 'model call') }))),
    (s.by_model_7d || []).length ? h('div', { class: 'panel__group' }, h('h3', { class: 'panel__h', text: 'By model, last 7 days' }),
      h('div', { class: 'bars' }, s.by_model_7d.map((m) => h('div', { class: 'bar' },
        h('span', { text: P.modelName(m.model) }), h('span', { class: 'bar__value', text: `${P.usd(m.usd)}, ${plural(m.calls, 'call')}` }),
        h('div', { class: 'bar__track' }, h('div', { class: 'bar__fill', style: `width:${Math.max(2, (100 * (m.usd || 0)) / max).toFixed(1)}%` })))))) : null,
    h('p', { class: 'panel__sub', text: 'Work above your per-task limit always asks first.' }));
}

// ---- refresh -------------------------------------------------------------------------------------
async function refreshEngagements() {
  const r = await api(`/api/engagements${S.showHidden ? '?include_hidden=1' : ''}`);
  S.engs = r.engagements || [];
  S.hiddenCount = Number(r.hidden_count) || 0;
  S.engById = new Map(S.engs.map((e) => [e.id, e]));
  S.mergedInto = new Map(S.engs.flatMap((e) => (e.merged || []).map((m) => [m, e.id])));
  // an engagement's saved data packs are the picker's starting choice on a browser that has none for it yet
  for (const e of S.engs) {
    const own = (e.settings || {}).packs;
    if (Array.isArray(own) && own.length && LS.get(`packs:${e.id}`, null) === null) LS.set(`packs:${e.id}`, own);
  }
  if (S.focus && !S.engById.has(S.focus)) setFocus(null);
  renderRail();
  renderFocus();
}

async function loadMedia(eids) {
  await Promise.all(eids.map(async (eid) => {
    try { S.media.set(eid, await api(`/api/engagements/${encodeURIComponent(eid)}/media`)); } catch { /* skip */ }
  }));
  updateRecent();
}

let refreshing = false;
async function refreshHealth() {
  const bar = document.getElementById('healthBar');
  if (!bar) return;
  try {
    const d = await api('/health/deep');
    const down = (d.services || []).filter((s) => !s.ok);
    if (!down.length) { bar.hidden = true; bar.replaceChildren(); return; }
    bar.replaceChildren(...down.map((s) => h('p', { class: 'healthbar__row' },
      h('b', { text: s.detail }), s.disables ? ` Affects: ${s.disables}.` : '')),
      // harness WS-H18: what the loop has been doing, one click away when something is wrong
      h('p', { class: 'healthbar__row' }, h('a', { href: '/api/harness', target: '_blank', rel: 'noopener', text: 'Harness report' })));
    bar.hidden = false;
  } catch { /* the page keeps working; the next poll tries again */ }
}

async function refreshAll() {
  if (refreshing) return;
  refreshing = true;
  if (S.focus) refreshStudio(S.focus);           // new uploads, collected sources and finished guides appear
  try {
    const [tasks, engs, appr, spend, digest] = await Promise.allSettled([
      api('/api/tasks'), api(`/api/engagements${S.showHidden ? '?include_hidden=1' : ''}`), api('/api/approvals'), api('/api/spend'), api('/api/digest')]);
    if (engs.status === 'fulfilled') {
      // the regular refresh keeps the "show hidden" choice and the hidden count, so the way back to a hidden
      // engagement never disappears after a reload (2026-11-19: it did, and 53 hidden engagements looked lost)
      S.engs = engs.value.engagements || [];
      S.hiddenCount = Number(engs.value.hidden_count) || 0;
      S.engById = new Map(S.engs.map((e) => [e.id, e]));
    }
    if (tasks.status === 'fulfilled') S.tasks = tasks.value.tasks || [];
    if (appr.status === 'fulfilled') S.approvals = appr.value.pending || [];
    if (spend.status === 'fulfilled') {
      S.spend = spend.value;
      $('#spendToday').textContent = P.usd(S.spend.today_usd);
      $('#railSpend').textContent = P.usd(S.spend.today_usd);
    }
    if (digest.status === 'fulfilled') { S.digest = digest.value; await loadDigestIds(); }
    const offline = [tasks, engs].every((x) => x.status === 'rejected');
    $('#statusWord').textContent = offline ? 'Service unreachable' : $('#statusWord').textContent;
    renderRail();
    renderFocus();
    if (!offline) updatePresence();
    updateBand();
    if (homeVisible()) updateRecent();
    updatePendingBar();
    if (!S.busy) pollEvents();
  } finally {
    refreshing = false;
  }
}

async function initEvents() {
  S.lastEvent = (S.digest && S.digest.last_event) || 0;
  try {
    const ev = await eventsSince(S.lastEvent, 20);
    if (ev.length) S.lastEvent = ev[ev.length - 1].id;
  } catch { /* the next poll catches up */ }
}

let polling = false;
async function pollEvents() {
  if (polling) return;
  polling = true;
  try {
    const ev = await eventsSince(S.lastEvent, 5);
    const mediaEngs = new Set();
    let taskChange = false;
    for (const e of ev) {
      S.lastEvent = Math.max(S.lastEvent, e.id);
      if (S.scene) S.scene.onEvent(e, S.conv);       // every step of this turn, live (the scene); other work's events
      if (S.liveBox && e.kind === 'approval_requested' && (!e.data || !e.data.conversation || e.data.conversation === S.conv)) {
        S.liveBox.append(h('span', { class: 'chip chip--ask', text: P.eventChip(e) }));     // no longer appear as chips here
      }
      if ((e.kind === 'image_generated' || e.kind === 'video_generated') && e.engagement_id) {
        mediaEngs.add(e.engagement_id);
        // A video is made after an approval, outside any answer: keep it in the conversation so a reload does not lose
        // it. Images come inside an answer (the reply shows them), and events from before this page opened are history.
        const path = e.data && e.data.path;
        if (e.kind === 'video_generated' && !S.busy && path && Number(e.ts || 0) >= PAGE_OPENED) {
          addMediaItem('video', `/api/engagements/${e.engagement_id}/files/${path}`, 'The video you approved is ready');
        }
      }
      if (e.kind === 'schedule_notice' && Number(e.ts || 0) >= PAGE_OPENED) scheduleNoticeShown(e);   // (29 Nov)
      if (/^task_/.test(e.kind)) taskChange = true;
      // field test 23 Nov (U2): a card on screen repaints when its work changes after it finished (voices rendered,
      // checks scored). The audio card kept "Script ready ... Make the audio" after the audio existed.
      if (e.task_id && ['audio_rendered', 'audio_failed', 'scorecard', 'task_done', 'task_failed'].includes(e.kind)
          && document.querySelector(`[data-task="${CSS.escape(e.task_id)}"]`)) refreshTask(e.task_id);
    }
    if (mediaEngs.size) loadMedia([...mediaEngs]);
    if (taskChange && !S.busy) {
      const r = await api('/api/tasks');
      S.tasks = r.tasks || [];
      if (homeVisible()) updateRecent();
      updatePresence();
    }
  } catch { /* the next poll tries again */ } finally {
    polling = false;
  }
}

// ---- start ---------------------------------------------------------------------------------------
async function init() {
  const railMark = $('#railMark');                 // the rail now carries the NXT Humans logo (26 Nov)
  if (railMark) railMark.append(presenceEl({ still: true }));
  $('#headMark').append(presenceEl({ live: true }));
  initOrchestra({ h, icon, presenceEl, P });
  initPlan({ h, icon, api, P, taskCard, toast });
  initLooks({ h, icon, api, toast, openSheet, closeSheet });
  syncScheduleTz();                                  // (29 Nov) schedules run in this computer's time zone
  initMindTree({ h, icon, api, ask: fillComposer });
  // "Ask about this" inside a study page: the wrapper page relays it from the sandboxed document. The text is the
  // document's, so it is only ever placed in the message box for the person to read and send, never sent by itself.
  window.addEventListener('message', (e) => {
    const d = e.data;
    if (e.origin !== location.origin || !d || d.ianext !== 'ask' || typeof d.text !== 'string') return;
    fillComposer(`Tell me more about this: ${d.text.replace(/\s+/g, ' ').slice(0, 400)}`);
  });
  wireComposer();
  wireVoice();
  wireDrop();
  wireSheet();
  initStudio({ api, h, icon, send, toast, openSheet, openEngagement, getFocus: () => S.focus,
    openFiles: () => $('#fileInput').click(), openPacks, packsLabel, fillComposer });
  initPacks({ api, h, icon, toast, LS, openSheet, closeSheet, getFocus: () => S.focus });     // the data packs research searches (2026-11-19)
  initEngagements({ api, h, toast, LS, plural, ago: P.ago, openSheet, closeSheet, openEngagement, setFocus, refreshPacks,
    refresh: refreshEngagements });                                        // engagements managed as projects (Gap 3)
  const brandsIn = (r) => { P.setBrands(r.brands); setBrandChoices(r.brands); };     // (3 Dec) brands added in Looks
  api('/api/brands').then(brandsIn).catch(() => {});
  document.addEventListener('ia:brands', (ev) => brandsIn(ev.detail || {}));
  $('#engManage').addEventListener('click', () => { closeRail(); openManager(); });
  // a pack choice made in the composer is saved as the engagement's default, so it follows the engagement
  document.addEventListener('ia:packs-chosen', (ev) => {
    if (!S.focus) return;
    api(`/api/engagements/${encodeURIComponent(S.focus)}/settings`, { method: 'POST', json: { settings: { packs: ev.detail.ids } } }).catch(() => {});
  });
  initMake({ h, icon, fillComposer, openSheet, closeSheet, detail: capDetail });
  // (27 Nov, owner) Web search: on, every question is answered from live web results until it is switched off; the
  // wording ("search the web", "latest news") still triggers it when it is off. Remembered in this browser.
  const webBtn = $('#webBtn');
  const paintWeb = () => {
    webBtn.setAttribute('aria-pressed', String(!!S.web));
    webBtn.title = S.web ? 'Web search is on: questions are answered from live web results. Click to switch it off.'
      : 'Web search: answer questions from live web results';
  };
  S.web = !!LS.get('web', false);
  paintWeb();
  webBtn.addEventListener('click', () => {
    S.web = !S.web;
    LS.set('web', S.web);
    paintWeb();
    toast(S.web ? 'Web search is on: your questions are answered from live web results.' : 'Web search is off.');
    $('#input').focus();
  });
  $('#engBtn').addEventListener('click', openEngagementPicker);           // the engagement a request is for                                  // everything IA Next makes, from the composer
  document.addEventListener('ia:packs', () => updateCoach());            // chosen packs count as naming the data
  $('#menuBtn').addEventListener('click', openRail);
  $('#pendingBar').addEventListener('click', openApprovals);
  $('#railClose').addEventListener('click', closeRail);
  $('#railScrim').addEventListener('click', closeRail);
  $('#newConv').addEventListener('click', () => {
    // owner, 25 Nov (E16): files uploaded and not yet sent with a message are still meant for the next one. They stay
    // attached, and the conversation opens in the engagement they were uploaded to.
    const carry = conversationFiles().filter((f) => f.fresh && f.engagement_id && S.engById.has(f.engagement_id));
    S.conv = null;
    S.items = [];
    LS.del('conv');
    // field test 23 Nov (A3): a new conversation kept the last engagement and the last pack choice, so the next
    // request ran inside unrelated work with a pack nobody chose for it. It starts clean: no engagement, packs on Auto.
    LS.del('packs:none');
    setFocus(carry.length ? carry[0].engagement_id : null);
    try { refreshPacks(); } catch { /* the picker repaints on its next open */ }
    $('#thread').replaceChildren();
    $('#attachments').replaceChildren();
    syncAttachments();
    if (carry.length) {
      const eng = S.engById.get(carry[0].engagement_id);
      pushItem({ type: 'files', engagement: eng ? eng.title : '', files: carry.filter((f) => f.engagement_id === carry[0].engagement_id) });
    }
    paintAttached();
    setDockSuggest([]);
    showView();
    closeRail();
    if (homeVisible()) { S.bandSig = ''; S.recentSig = ''; updateBand(); updateRecent(); }
    $('#scroll').scrollTop = 0;
    $('#input').focus();
  });

  try { const seats = await api('/api/seats'); S.threshold = seats.task_spend_approval_usd || 3; } catch { /* default */ }
  await refreshAll();
  if (S.items.length) renderThread(); else showView();
  renderFocus();
  refreshStudio(S.focus);
  await initEvents();
  loadMedia(S.engs.slice(0, 12).map((e) => e.id));

  setInterval(refreshAll, 15000);
  // Uplift plan WS-3 step 1: say what is down and what that disables (22 Nov: second-brain search was dead for hours
  // after the embedder stopped, and no screen said so).
  refreshHealth();
  setInterval(refreshHealth, 60000);
  setInterval(pollTasks, 3000);
  setInterval(tickClocks, 1000);
  pollTasks();
  if (window.matchMedia('(min-width: 921px)').matches) $('#input').focus();
}

init();
