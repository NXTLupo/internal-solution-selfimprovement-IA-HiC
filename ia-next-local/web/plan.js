// The plan card: before an artifact is made, the agent's request to the studio comes back as a plan (ia_next/plan.py).
// The card shows each step, which are required, what each does and how long it is expected to take on this machine.
// The person switches the optional steps on or off and starts it. Once started, the same rows show what is running,
// and the work's own cards appear beneath them.

import { dot } from './orchestra.js';
import { openLooks } from './looks.js';

let kit = null;                        // { h, icon, api, P, taskCard, toast }
export function initPlan(k) { kit = k; }

function timeWords(s, P) {
  if (s.key === 'material') return '';
  if (s.seconds == null) return 'not yet timed';
  return `about ${P.duration(s.seconds)}`;
}

function timeTitle(s) {
  if (s.seconds == null) return 'This step has not finished on this machine yet, so there is no time to show';
  return s.runs ? `The middle value of the last ${s.runs} finished run${s.runs === 1 ? '' : 's'} on this machine`
    : 'Measured once when this build was set up; it updates as runs finish here';
}

// (2 Dec, owner: "I want to be able to hand select (and give the user the ability to hand select) any image style with
// any theme! And have a preview so they see what that looks like prior to committing!!!") The page theme and the picture
// style are two independent choices, shown as one Look row that opens a picker with a live preview (/design/, served by
// ia_next/themepreview.py). The same picker sets the page and panel backgrounds and the brand's own faces ("background
// colors on each panel and background of each deliverable can be modified by the user"), and keeps a look as the start
// for one kind of work ("set default themes for each deliverable separately"). The picker itself is web/looks.js, shared
// with the Looks gallery on the rail, where every deliverable's starting look is set.
const LOOK_KEYS = ['theme', 'pictures'];
const LOOK_KIND = { start_deck: 'deck', start_diagram: 'diagram', start_journey_map: 'journey_map' };   // materials.TOOL_KIND

export function planCard(pid) {
  const { h, api } = kit;
  const el = h('section', { class: 'plan', 'data-plan': pid, 'data-status': 'loading', 'aria-label': 'Plan for this work' },
    h('p', { class: 'plan__loading', text: 'Writing the plan.' }));
  const st = { plan: null, off: new Set(), timer: null, shown: new Set(), busy: false, chosen: {} };

  async function load() {
    try {
      st.plan = await api(`/api/plans/${encodeURIComponent(pid)}`);
      if (st.plan.status === 'proposed' && !st.touched) {
        st.off = new Set(st.plan.steps.filter((s) => !s.required && !s.on).map((s) => s.key));
      }
      paint();
    } catch (e) {
      el.replaceChildren(h('p', { class: 'plan__loading', text: e.status === 404 ? 'This plan is no longer available.' : 'The plan could not be loaded.' }));
    }
    clearTimeout(st.timer);
    const finding = st.plan && st.plan.status === 'proposed' && st.plan.video_status === 'finding';
    if (st.plan && (st.plan.status === 'running' || finding) && el.isConnected) st.timer = setTimeout(load, 3000);
  }

  // (28 Nov, owner: a deck "from this engagement" with no data pack offered pack-channel videos about rocket clubs) the
  // card's YouTube offer follows what the card shows: its period, its "Data packs" choice, and its research step. A
  // change asks for the offer that fits it (kept per choice on the server, so going back asks YouTube nothing).
  const VIDEO_KEYS = ['period', 'pack_choice'];

  // (3 Dec) the card's backgrounds and type: colours belong to the theme they came with (materials.default_look), so a
  // theme changed on the card keeps only the type adjustments
  function cardLook(looks) {
    if (st.chosen.look) return st.chosen.look;
    const lk = { ...(st.plan.look || {}) };
    const t = looks.find((o) => o.key === 'theme');
    if (t && st.chosen.theme != null && st.chosen.theme !== t.value) for (const c of ['paper', 'panel', 'ink', 'head', 'accent']) delete lk[c];
    return lk;
  }

  // the Look row: the theme, the picture style and any own backgrounds or faces, and the way into the picker
  function lookRow(looks, proposed) {
    const name = (k) => {
      const o = looks.find((x) => x.key === k);
      if (!o) return '';
      const v = st.chosen[k] ?? o.value;
      return (o.choices.find((c) => c.value === v) || {}).label || v;
    };
    const lk = cardLook(looks);
    const dot = (hex, what) => h('span', { class: 'plan__lookdot', style: `background:${hex}`, title: `${what} ${hex}` });
    return h('div', { class: 'plan__opt plan__look' },
      h('span', { class: 'plan__optk', text: 'Look' }),
      h('button', { type: 'button', class: 'plan__lookb', disabled: proposed ? null : '',
        title: 'Choose a page theme, a picture style and backgrounds, and see this work in them before it starts',
        onclick: () => openLook(looks) },
        looks.some((o) => o.key === 'theme') ? h('span', null, h('b', { text: 'Theme ' }), name('theme')) : null,
        looks.some((o) => o.key === 'pictures') ? h('span', null, h('b', { text: 'Pictures ' }), name('pictures')) : null,
        lk.paper || lk.panel ? h('span', null, h('b', { text: 'Backgrounds ' }), lk.paper ? dot(lk.paper, 'Page') : null, lk.panel ? dot(lk.panel, 'Panels') : null) : null,
        lk.type === 'brand' ? h('span', null, h('b', { text: 'Type ' }), 'the brand’s') : null,
        proposed ? h('span', { class: 'plan__lookgo', text: 'Choose and preview' }) : null));
  }

  // the Look picker (web/looks.js) opened on this card's deliverable; "Use this look" applies it to the card
  function openLook(looks) {
    const allowed = Object.fromEntries(LOOK_KEYS.map((k) => [k, new Set(((looks.find((o) => o.key === k) || {}).choices || []).map((c) => c.value))]));
    const val = (k) => st.chosen[k] ?? (looks.find((o) => o.key === k) || {}).value;
    const bopt = (st.plan.options || []).find((o) => o.key === 'brand');
    openLooks({ kind: st.plan.look_kind || LOOK_KIND[st.plan.tool], theme: val('theme'), pictures: val('pictures'), look: cardLook(looks),
      brand: st.chosen.brand ?? (bopt && bopt.value) ?? 'nxt', allowed,
      onUse: (pick) => {
        for (const k of LOOK_KEYS) if (looks.some((o) => o.key === k)) st.chosen[k] = pick[k];
        st.chosen.look = { ...pick.look };
        // a brand tile ("Northeastern standard") picked on a card sets this run's brand, when the card offers that brand
        if (bopt && pick.brand && (bopt.choices || []).some((c) => c.value === pick.brand)) st.chosen.brand = pick.brand;
        paint();
      } });
  }

  function refreshVideos() {
    clearTimeout(st.vtimer);
    st.vtimer = setTimeout(async () => {
      const p = st.plan;
      if (!p || p.status !== 'proposed') return;
      const options = {};
      for (const o of p.options || []) if (VIDEO_KEYS.includes(o.key)) options[o.key] = st.chosen[o.key] ?? o.value;
      const rs = p.steps.find((s) => s.key === 'research');
      const research = !rs || rs.required || !st.off.has(rs.key);
      try {
        st.plan = await api(`/api/plans/${encodeURIComponent(pid)}/videos`, { method: 'POST', json: { options, research } });
        const ids = new Set((st.plan.videos || []).map((v) => v.id));
        if (st.chosen.video_picks) st.chosen.video_picks = st.chosen.video_picks.filter((x) => ids.has(x));
        paint();
        load();
      } catch { /* the card keeps the offer it has */ }
    }, 600);
  }

  function paint() {
    const { P, icon, taskCard, toast } = kit;
    const p = st.plan;
    const proposed = p.status === 'proposed';
    el.dataset.status = p.status;
    const isOn = (s) => (proposed ? s.required || !st.off.has(s.key) : s.on);
    const rstep = p.steps.find((s) => s.key === 'research');
    const researchOn = !rstep || isOn(rstep);      // Library pages and videos are read only by the research step
    const total = p.steps.filter(isOn).reduce((n, s) => n + (s.seconds || 0), 0);
    const untimed = p.steps.some((s) => isOn(s) && s.seconds == null);
    const word = { proposed: 'Plan', running: 'In progress', done: 'Finished', failed: 'Did not finish', dismissed: 'Set aside' }[p.status] || 'Plan';

    const head = h('header', { class: 'plan__head' },
      h('div', { class: 'plan__what' },
        h('p', { class: 'plan__kicker', text: `${word} · ${p.label}` }),
        p.request ? h('p', { class: 'plan__ask', text: p.request }) : null),
      proposed ? h('p', { class: 'plan__total mono', title: 'The steps that are switched on, added up' },
        total ? `about ${P.duration(total)}` : '', untimed ? h('span', { class: 'plan__plus', text: total ? ' and more' : 'not yet timed' }) : null) : null);

    const rows = p.steps.map((s, i) => {
      const on = isOn(s);
      const state = proposed ? (s.key === 'material' ? 'done' : on ? 'waiting' : 'skipped') : s.state;
      const ctl = h('span', { class: 'plan__ctl' });
      if (proposed && !s.required) {
        const sw = h('button', { class: 'switch', type: 'button', role: 'switch', 'aria-checked': String(on), 'aria-label': `${s.name}: ${on ? 'on' : 'off'}`,
          onclick: () => {
            st.touched = true; if (st.off.has(s.key)) st.off.delete(s.key); else st.off.add(s.key); paint();
            if (s.key === 'research') refreshVideos();
          } }, h('i'));
        ctl.append(sw);
      } else if (proposed && s.key !== 'material') {
        ctl.append(h('span', { class: 'plan__req', text: 'Required' }));
      } else if (!proposed && state === 'skipped') {
        ctl.append(h('span', { class: 'plan__req', text: 'Skipped' }));
      }
      const body = h('div', { class: 'plan__body' },
        h('p', { class: 'plan__name', text: s.name }),
        h('p', { class: 'plan__does', text: s.does }),
        // a note that explains why a step is off ("Off because you asked for work from your files only") shows while it
        // is off; every other note describes the step when it runs (28 Nov: the off note showed only once switched on)
        s.note && (/^Off\b/.test(s.note) ? !on : on) ? h('p', { class: 'plan__note', text: s.note }) : null);
      return h('li', { class: 'plan__step', 'data-state': state, style: `--i:${i}` },
        dot(state === 'skipped' ? 'waiting' : state), body,
        h('span', { class: 'plan__dur mono', title: timeTitle(s), text: on ? timeWords(s, P) : '' }), ctl);
    });

    // the choices this artifact takes (shape, detail, format, length, brand): one row of small pickers
    const looks = (p.options || []).filter((o) => LOOK_KEYS.includes(o.key));
    const plainOpts = (p.options || []).filter((o) => !LOOK_KEYS.includes(o.key));
    const opts = (p.options || []).length ? h('div', { class: 'plan__opts' }, plainOpts.map((o) => {
      const value = st.chosen[o.key] ?? o.value;
      return h('div', { class: 'plan__opt', role: 'radiogroup', 'aria-label': o.label },
        h('span', { class: 'plan__optk', text: o.label }),
        h('span', { class: 'seg' }, o.choices.map((c) => h('button', { type: 'button', role: 'radio', class: 'seg__b',
          'aria-checked': String(c.value === value), disabled: proposed ? null : '',
          onclick: () => { st.chosen[o.key] = c.value; paint(); if (VIDEO_KEYS.includes(o.key)) refreshVideos(); } }, c.label))));
    }), looks.length ? lookRow(looks, proposed) : null) : null;

    // (29 Nov, memory plan approach 6) the person's preferences that apply to this work, from their memory: each a switch,
    // on unless switched off; a kept plan-card choice has already set its picker above. Off ones never reach the writer.
    const memItems = [...(p.prefs_applied || []).map((x) => ({ id: x.id, claim: x.claim })), ...(p.preferences || []),
      ...(p.voice ? [p.voice] : [])];
    const memOff = new Set(st.chosen.prefs_off || p.prefs_off || []);
    const memBox = memItems.length ? h('div', { class: 'plan__mem', role: 'group', 'aria-label': 'From your memory' },
      h('span', { class: 'plan__optk', text: 'From your memory' }),
      h('span', { class: 'plan__memchips' }, memItems.filter((x) => proposed || !memOff.has(x.id)).map((x) => {
        const on = !memOff.has(x.id);
        return h('button', { type: 'button', role: 'switch', class: 'plan__memchip', 'aria-checked': String(on), disabled: proposed ? null : '',
          title: proposed ? (on ? 'Used for this work. Click to leave it out.' : 'Left out of this work. Click to use it.') : 'Used for this work',
          onclick: () => {
            const cur = new Set(st.chosen.prefs_off || p.prefs_off || []);
            if (cur.has(x.id)) cur.delete(x.id); else cur.add(x.id);
            st.chosen.prefs_off = [...cur];
            paint();
          } }, x.claim);
      }))) : null;

    // what the studio was asked to make, to read before starting (the outline of a deck, the persona of a journey)
    const brief = (p.brief || []).length ? h('dl', { class: 'plan__brief' }, p.brief.flatMap((b) => [
      h('dt', { text: b.label }),
      h('dd', null, b.items ? h('ol', null, b.items.map((x) => h('li', { text: x }))) : b.value)])) : null;

    // (27 Nov, owner) pages the Library already holds from this period: offered unticked, used only when ticked. Closed
    // until opened (detail on demand); it stays open and keeps its ticks while the card repaints.
    const lib = proposed && !researchOn ? [] : (p.library || []);
    const picked = new Set(st.chosen.library_picks || p.library_picks || []);
    const libBox = lib.length ? h('details', { class: 'plan__lib', open: st.libOpen || null,
      ontoggle: (ev) => { st.libOpen = ev.target.open; } },
      h('summary', { class: 'plan__libsum', text: `In your Library: ${lib.length} page${lib.length === 1 ? '' : 's'} from this period` }),
      h('p', { class: 'plan__libnote', text: proposed ? 'Used only if you tick them.' : (picked.size ? 'Ticked pages were read first.' : 'None were ticked.') }),
      h('ul', { class: 'plan__libl' }, lib.map((x) => h('li', null, h('label', { class: 'plan__libi' },
        h('input', { type: 'checkbox', checked: picked.has(x.id) || null, disabled: proposed ? null : true,
          onchange: (ev) => {
            const cur = new Set(st.chosen.library_picks || []);
            if (ev.target.checked) cur.add(x.id); else cur.delete(x.id);
            st.chosen.library_picks = [...cur];
          } }),
        h('span', { class: 'plan__libt', text: x.title }),
        h('span', { class: 'plan__libm mono', text: [x.publisher, x.date].filter(Boolean).join(', ') })))))) : null;

    // (28 Nov, owner) ten YouTube videos on the subject: thumbnail, headline and run time first; only the ones ticked are
    // transcribed, the rest are skipped. Found after the card appears ("Finding videos" until then).
    const vids = proposed && !researchOn ? [] : (p.videos || []);
    const vpicked = new Set(st.chosen.video_picks || p.video_picks || []);
    const mins = (s) => (s ? `${Math.floor(s / 60)}:${String(Math.round(s % 60)).padStart(2, '0')}` : '');
    const vidBox = proposed && !researchOn ? null
      : p.video_status === 'finding' ? h('p', { class: 'plan__libnote', text: 'Finding YouTube videos on this subject…' })
      : proposed && p.video_status === 'none' ? h('p', { class: 'plan__libnote', text: 'No YouTube video on this subject from this period.' })
      : vids.length ? h('details', { class: 'plan__vids', open: st.vidOpen ?? true, ontoggle: (ev) => { st.vidOpen = ev.target.open; } },
        h('summary', { class: 'plan__libsum', text: `YouTube: ${vids.length} video${vids.length === 1 ? '' : 's'} to choose from` }),
        h('p', { class: 'plan__libnote', text: proposed ? 'Tick the ones to transcribe. The rest are skipped.'
          : (vpicked.size ? `${vpicked.size} ticked for transcription.` : 'None were ticked, so no video was read.') }),
        h('ul', { class: 'plan__vidl' }, vids.map((v) => h('li', null, h('label', { class: 'plan__vid' },
          h('input', { type: 'checkbox', checked: vpicked.has(v.id) || null, disabled: proposed ? null : true,
            'aria-label': `Transcribe: ${v.title}`,
            onchange: (ev) => {
              const cur = new Set(st.chosen.video_picks || []);
              if (ev.target.checked) cur.add(v.id); else cur.delete(v.id);
              st.chosen.video_picks = [...cur];
            } }),
          h('span', { class: 'plan__vidimg' },
            h('img', { src: v.thumb, alt: '', loading: 'lazy', referrerpolicy: 'no-referrer' }),
            v.duration ? h('span', { class: 'found__time', text: mins(v.duration) }) : null),
          h('span', { class: 'plan__vidt' }, h('a', { href: v.url, target: '_blank', rel: 'noopener noreferrer', text: v.title }),
            h('span', { class: 'plan__libm mono', text: [v.channel, v.date].filter(Boolean).join(', ') }))))))) : null;

    const kids = [head, brief, opts, memBox, libBox, vidBox, h('ol', { class: `plan__steps orc${st.painted ? '' : ' plan__steps--in'}` }, rows)];
    st.painted = true;

    if (proposed) {
      const go = h('button', { class: 'btn btn--accent', type: 'button', disabled: st.busy || null,
        onclick: async () => {
          st.busy = true; paint();
          try {
            st.plan = await api(`/api/plans/${encodeURIComponent(pid)}/start`, { method: 'POST', json: { skip: [...st.off], options: st.chosen } });
          } catch (e) { toast(`The plan did not start: ${e.message}`); }
          st.busy = false;
          load();
        } }, icon('send', 'ic--sm'), 'Start');
      const no = h('button', { class: 'btn btn--quiet', type: 'button', disabled: st.busy || null,
        onclick: async () => {
          try { st.plan = await api(`/api/plans/${encodeURIComponent(pid)}/dismiss`, { method: 'POST' }); paint(); } catch (e) { toast(e.message); }
        } }, 'Not now');
      kids.push(h('footer', { class: 'plan__foot' }, go, no));
    } else if (p.note) {
      kids.push(h('p', { class: `plan__outcome${p.status === 'failed' ? ' plan__outcome--bad' : ''}`, text: p.note }));
    }

    // the work this plan started, each on its own live card, added once
    const work = el.querySelector('.plan__work') || h('div', { class: 'plan__work' });
    for (const tid of [p.research_task, p.task_id]) {
      if (tid && !st.shown.has(tid)) { st.shown.add(tid); work.append(taskCard(tid)); }
    }
    kids.push(work);
    el.replaceChildren(...kids.filter(Boolean));
  }

  load();
  return el;
}
