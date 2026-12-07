// The Looks gallery (2 Dec). Owner: "I want to be able to hand select (and give the user the ability to hand select) any
// image style with any theme! And have a preview so they see what that looks like prior to committing!!!", "make sure
// that background colors on each panel and background of each deliverable can be modified by the user", "I WANT
// 127.0.0.1:9460/design/ to be an interactive preview gallery INSIDE OF IA NXT LOCAL UI! And I want the user to be able
// to set defaults for every deliverable inside this gallery picker and be able to apply them ... with the ability to
// change color".
//
// One picker, two doors. From the rail ("Looks") it lists every deliverable; the person picks one, chooses a page theme,
// a picture style, page and panel backgrounds and the type, sees the deliverable in it (/design/, ia_next/themepreview.py)
// and sets it as that deliverable's default, or every deliverable's. From a plan card it opens on that card's
// deliverable, and "Use this look" applies the choice to the card (with a switch to keep it as the default too).
// Defaults live in the app (materials.defaults, PUT /api/design/defaults) and reach every builder at render time.
//
// (3 Dec, owner) "The brand should be set run by run ... Having the brand switcher here is just to test out the different
// themes and picture styles": the brand row only changes the preview; a default is a theme, a picture style and
// adjustments, applied in whatever brand a run uses. "I want to be able to select regions, text, images, etc., by
// clicking on them, to be able to intelligently change their colors, type size and weight, and image styles": a click
// in the preview picks the role of what was clicked (the page, panels, text, headings, the accent, pictures), every
// element in that role is outlined, and the bar shows that role's controls. The change applies to the role, so it holds
// across every slide and page, and every run (materials.clean_look, look_rules, deck._font).

let onFrameMessage = null;             // the open picker's handler for messages from its preview
addEventListener('message', (e) => { if (onFrameMessage) onFrameMessage(e); });

let kit = null;                        // { h, icon, api, toast, openSheet, closeSheet }
export function initLooks(k) { kit = k; }

const SLOTS = ['cover', 'info', 'per'];          // the specimen slots that carry a picture (themepreview.SUBJECTS)
const HEX = /^#?[0-9a-fA-F]{6}$/;
// (3 Dec) the brands come from GET /api/design/looks (brands.py: the shipped three and any added here), then "theme",
// the theme as drawn with its own colours and type and no brand mark (owner: "a pure theme selection option")
const BRAND_SAYS = 'Only the preview. Each run uses the brand chosen for it, and a default applies in that brand.';
const ROLES = [['page', 'Page'], ['panel', 'Panels'], ['ink', 'Text'], ['head', 'Headings'], ['accent', 'Accent'], ['pictures', 'Pictures']];
const ROLE_SAYS = {
  page: 'The page behind everything.',
  panel: 'Every panel and card.',
  ink: 'All body text, and bands drawn in the text colour.',
  head: 'Every heading and slide title. On a dark band a heading keeps its light type.',
  accent: 'Bars, rules, highlights and accent words.',
  pictures: 'Every picture in this work.',
};
const HEAD_SIZES = [['', 'Theme’s'], ['0.9', 'Smaller'], ['1.1', 'Larger'], ['1.2', 'Largest']];
const HEAD_WEIGHTS = [['', 'Theme’s'], ['400', 'Regular'], ['500', 'Medium'], ['600', 'Semibold'], ['700', 'Bold'], ['800', 'Black']];
const BODY_SIZES = [['', 'Theme’s'], ['1.08', 'Larger'], ['1.15', 'Largest']];

// opts: { kind, theme, pictures, look, brand, allowed: {theme: Set, pictures: Set}, onUse(pick) }. Without onUse it is
// the gallery: every deliverable, defaults set from here.
export async function openLooks(opts = {}) {
  const { h, api, icon, toast, openSheet, closeSheet } = kit;
  let d;
  try { d = await api('/api/design/looks'); } catch { toast('The looks could not be loaded. Try again in a moment.'); return; }
  const gallery = !opts.onUse;
  const kinds = d.deliverables || [];
  let kind = kinds.some((k) => k.id === opts.kind) ? opts.kind : (kinds[0] || {}).id;
  let defs = { ...(d.defaults || {}) };
  const themes = d.themes.filter((t) => !opts.allowed || !opts.allowed.theme || !opts.allowed.theme.size || opts.allowed.theme.has(t.id));
  const pics = d.pictures.filter((x) => !opts.allowed || !opts.allowed.pictures || !opts.allowed.pictures.size || opts.allowed.pictures.has(x.id));
  const startFor = (k) => {
    const x = defs[k] || {};
    return { theme: x.theme || d.default_theme, pictures: x.pictures || d.default_pictures, look: { ...(x.look || {}) } };
  };
  let pick = gallery ? startFor(kind) : { theme: opts.theme ?? startFor(kind).theme, pictures: opts.pictures ?? startFor(kind).pictures,
    look: { ...(opts.look ?? startFor(kind).look) } };
  let brand = opts.brand || 'nxt';
  let brands = d.brands || [];
  // a draft brand is offered only in the gallery, so it can be checked in every deliverable before it goes live
  const shown = () => brands.filter((b) => gallery || b.status === 'live');
  const brandList = () => [...shown().map((b) => [b.id, b.status === 'draft' ? `${b.short} (draft)` : b.short]), ['theme', 'Theme’s own']];
  const brandShort = () => (brands.find((b) => b.id === brand) || {}).short || 'Brand';
  let samples = {};
  let saveDefault = false;
  let role = 'page';                   // the role whose controls the bar shows (picked by a click in the preview)
  const K = () => kinds.find((k) => k.id === kind) || { label: 'this work', only: 'cover,ins,info' };
  const kindWord = () => K().label.toLowerCase();
  const kindsWord = () => { const w = kindWord(); return /s$/.test(w) ? w : `${w}s`; };     // personas, flashcards stay as they are
  const themeName = (id) => (themes.find((t) => t.id === id) || {}).label || 'Brand standard';
  const picName = (id) => (pics.find((w) => w.id === id) || {}).label || id;
  const summary = (x) => [`${themeName(x.theme)} pages`, x.pictures ? `${picName(x.pictures)} pictures` : '',
    x.look && (x.look.paper || x.look.panel) ? 'own backgrounds' : '',
    x.look && (x.look.ink || x.look.head || x.look.accent) ? 'own colours' : '',
    x.look && (x.look.head_size || x.look.head_weight || x.look.body_size) ? 'own type sizes' : '',
    x.look && x.look.type === 'brand' ? 'brand faces' : '']
    .filter(Boolean).join(', ');

  // ---- the preview ----
  const frame = h('iframe', { class: 'look__frame', title: 'Preview in the chosen look' });
  const status = h('p', { class: 'look__status', 'aria-live': 'polite' });
  const fitNote = h('p', { class: 'look__fit', 'aria-live': 'polite' });
  // (3 Dec, owner: "Editing the style of a journeymap should be done on the deliverable not the pptx form of that
  // deliverable!") A deliverable whose own form is a page is drawn by its own renderer (/design/real, lookpreview.py);
  // the deck's slides and a prototype's screen keep their specimens (/design/).
  const slotsOf = () => (K().real ? (K().slots || '') : K().only).split(',').filter((k) => SLOTS.includes(k));
  async function show() {
    const s = Object.entries(samples).map(([k, n]) => `${k}:${n}`).join(',');
    const q = K().real
      ? new URLSearchParams({ kind, brand, theme: pick.theme, world: pick.pictures, look: JSON.stringify(pick.look), edit: '1' })
      : new URLSearchParams({ bare: '1', view: 'one', kit: 'on', edit: '1', brand, theme: pick.theme, world: pick.pictures, only: K().only,
        type: pick.look.type === 'brand' ? 'brand' : 'theme', look: JSON.stringify(pick.look) });
    if (role) q.set('sel', role);
    if (s) q.set('sample', s);
    let y = 0;                                                  // a redraw of the same work keeps the place being edited
    try { if (K().real && shownKind === kind) y = Math.round(frame.contentWindow.scrollY || 0); } catch { /* not loaded */ }
    if (y) q.set('y', String(y));
    shownKind = kind;
    shownLook = JSON.stringify(pick.look);
    frame.src = `${K().real ? '/design/real' : '/design/'}?${q}`;
    fitNote.textContent = '';
    drawBtn.hidden = !slotsOf().length;
  }
  // a message sent while the preview loads is lost: when it has loaded it is told the role, and the look if it moved meanwhile
  let shownLook = '', shownKind = '';
  frame.addEventListener('load', () => {
    if (!frame.contentWindow) return;
    frame.contentWindow.postMessage({ type: 'look:select', role }, '*');
    if (JSON.stringify(pick.look) !== shownLook) send();
  });
  // a change to colours or type reaches the open preview in place (it keeps what is selected); anything else reloads it
  function send() {
    if (!frame.contentWindow || K().real) return show();        // a real page is drawn again by its renderer
    frame.contentWindow.postMessage({ type: 'look:set', look: pick.look, world: pick.pictures }, '*');
  }

  // ---- tiles: themes and picture styles ----
  let tiles = [];
  let paintTabs = () => {};
  const reg = (b) => { tiles.push(b); return b; };
  // a thumbnail tries each source in turn; with none drawn it names the style in words, never an empty box
  const thumb = (src, word, alts = [], said = '') => {
    const box = h('span', { class: 'look__thumb' });
    const none = () => { if (!word && said) box.append(h('i', { class: 'look__said', text: said })); };
    const left = [...alts];
    if (src) box.append(h('img', { src, alt: '', loading: 'lazy', onerror: (e) => { const n = left.shift(); if (n) e.target.src = n; else { e.target.remove(); none(); } } }));
    else none();
    if (word) box.append(h('i', { text: word }));
    return box;
  };
  const ownSrc = () => (pick.theme === d.default_theme ? '' : `/design/hallmark/${pick.theme}.jpg`);
  const nowEl = h('p', { class: 'look__now' });
  function mark() {
    tiles = tiles.filter((b) => b.isConnected);
    tiles.forEach((b) => {
      const k = b.dataset.k;
      const v = k === 'type' ? (pick.look.type || 'theme') : k === 'brand' ? brand : k === 'role' ? role
        : k === 'brandlook' ? (pick.theme === d.default_theme ? brand : '')
        : k in pick ? pick[k] : String(pick.look[k] ?? '');
      b.setAttribute('aria-checked', String(v === b.dataset.v));
    });
    nowEl.textContent = `${gallery ? `${K().label}: ` : ''}${summary(pick)}`;
    const own = tiles.find((b) => b.dataset.k === 'pictures' && b.dataset.v === 'hallmark');
    if (own) own.querySelector('.look__thumb').replaceWith(thumb(ownSrc(), ownSrc() ? '' : 'Theme'));
    paintSaved();
    paintTabs();
    useBtn.lastChild.textContent = gallery ? `Set as the default for ${kindWord()}` : 'Use this look';
  }
  const changed = (pictures) => { if (pictures) samples = {}; status.textContent = ''; mark(); show(); };
  // (3 Dec, owner: "none of the theme's own styles work!") colours chosen in one theme and brand belong to that pair: a
  // deck default with a white page and teal text painted every theme the person clicked in teal on white. Picking another
  // theme or previewing another brand drops them; type sizes, weights and faces carry over.
  const COLOURS = ['paper', 'panel', 'ink', 'head', 'accent'];
  const dropColours = () => { COLOURS.forEach((c) => delete pick.look[c]); };
  const choose = (k, v) => { if (k === 'theme' && v !== pick.theme) dropColours(); pick[k] = v; changed(true); };
  const setLook = (k, v) => {
    if (v) pick.look[k] = v; else delete pick.look[k];
    status.textContent = ''; mark();
    if (k === 'type') show(); else send();
  };
  const tile = (k, x, th) => reg(h('button', { type: 'button', role: 'radio', class: 'look__tile', 'data-k': k, 'data-v': x.id,
    title: x.material || x.lineage || '', onclick: () => choose(k, x.id) }, th, h('span', { class: 'look__name', text: x.label })));
  const genres = [];
  themes.forEach((t) => { let g = genres.find((x) => x.name === t.genre); if (!g) genres.push(g = { name: t.genre, items: [] }); g.items.push(t); });
  // (3 Dec, owner: "add the NXT, Northeastern, and Deciem branded themes as LOOKS") each brand's own pages are a look
  // beside the fifty themes: a tile sets Brand standard and the brand. In the gallery the brand is the preview's; on a
  // plan card it is the run's (onUse returns it).
  const brandTiles = h('div', { class: 'look__grid' });
  const brandThumb = (b) => h('span', { class: 'look__thumb look__bthumb', style: `background:${b.rail}` },
    h('b', { class: 'look__bname', text: b.short, style: `font-family:'${b.display}',var(--font-display);${b.caps ? 'text-transform:uppercase;' : ''}` }),
    h('i', { class: 'look__bbar', style: `background:${b.accent}`, 'aria-hidden': 'true' }),
    h('i', { class: 'look__bpaper', style: `background:${b.paper}`, 'aria-hidden': 'true' }));
  const paintBrandTiles = () => brandTiles.replaceChildren(...shown().map((b) => reg(h('button', { type: 'button', role: 'radio',
    class: 'look__tile', 'data-k': 'brandlook', 'data-v': b.id, title: `${b.name}: the brand’s own pages`, onclick: () => pickBrandLook(b.id) },
    brandThumb(b), h('span', { class: 'look__name', text: `${b.short} standard${b.status === 'draft' ? ' (draft)' : ''}` })))));
  function pickBrandLook(id) {
    if (pick.theme !== d.default_theme || id !== brand) dropColours();
    pick.theme = d.default_theme; brand = id;
    paintBrands(); paintBg(); paintPics(); changed(true);
  }
  const themeBox = h('div', { role: 'radiogroup', 'aria-label': 'Page theme' },
    themes.some((t) => t.id === d.default_theme) ? [h('p', { class: 'look__g', text: 'Brands' }), brandTiles] : null,
    genres.filter((g) => g.name !== 'brand').map((g) => [
      h('p', { class: 'look__g', text: g.name }),
      h('div', { class: 'look__grid' }, g.items.map((t) => tile('theme', t, thumb(`/design/hallmark/${t.id}.jpg`, '')))),
    ]));
  const picBox = h('div', { class: 'look__grid', role: 'radiogroup', 'aria-label': 'Picture style' });
  const paintPics = () => picBox.replaceChildren(...pics.map((x) => tile('pictures', x,
    x.id === 'hallmark' ? thumb(ownSrc(), ownSrc() ? '' : 'Theme')
      : x.id === 'typographic' ? thumb('', 'Aa')
        : thumb(`/design/pictures/${picBrand()}_${x.id}_cover.png`, '', [`/design/pictures/nxt_${x.id}_cover.png`,
          `/design/pictures/${picBrand()}_${x.id}_place.png`, `/design/pictures/nxt_${x.id}_place.png`], x.lineage || x.label))));
  // Theme's own has no example pictures of its own: it shows the NXT drawing of each style (lookpreview does the same)
  function picBrand() { return brand === 'theme' ? 'nxt' : brand; }

  // ---- backgrounds and type ----
  const bgBox = h('div', { class: 'look__bgs' });
  const swatchRow = (k, what, palette) => {
    const hex = h('input', { class: 'look__hex', type: 'text', maxlength: '7', spellcheck: 'false', autocomplete: 'off',
      placeholder: '#RRGGBB', 'aria-label': `${what}: any colour as #RRGGBB`, value: pick.look[k] || '' });
    const apply = () => {
      const v = hex.value.trim();
      if (!v) { setLook(k, ''); return; }
      if (!HEX.test(v)) { hex.setAttribute('aria-invalid', 'true'); return; }
      hex.removeAttribute('aria-invalid');
      setLook(k, `#${v.replace('#', '').toUpperCase()}`);
    };
    hex.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); apply(); } });
    hex.addEventListener('change', apply);
    return h('div', { class: 'look__bg' },
      h('span', { class: 'look__bgk', text: what }),
      h('div', { class: 'look__sw', role: 'radiogroup', 'aria-label': what },
        reg(h('button', { type: 'button', role: 'radio', class: 'look__swb look__swb--own', 'data-k': k, 'data-v': '',
          title: 'The theme’s own', onclick: () => { hex.value = ''; setLook(k, ''); } }, 'Theme’s own')),
        (((palette === 'ink' ? d.ink_swatches : d.swatches) || {})[brand] || []).map((c) => reg(h('button', { type: 'button', role: 'radio', class: 'look__swb', 'data-k': k,
          'data-v': c.hex, title: `${c.name} ${c.hex}`, 'aria-label': `${c.name} ${c.hex}`, style: `background:${c.hex}`,
          onclick: () => { hex.value = c.hex; setLook(k, c.hex); } }))),
        hex));
  };
  const seg = (k, what, options, cast) => h('div', { class: 'look__bg' }, h('span', { class: 'look__bgk', text: what }),
    h('span', { class: 'seg', role: 'radiogroup', 'aria-label': what },
      options.map(([v, t]) => reg(h('button', { type: 'button', role: 'radio', class: 'seg__b', 'data-k': k, 'data-v': v,
        onclick: () => setLook(k, v ? cast(v) : '') }, t)))));
  const roleBar = h('div', { class: 'look__bg look__roles' }, h('span', { class: 'look__bgk', text: 'Change' }),
    h('span', { class: 'seg', role: 'radiogroup', 'aria-label': 'What to change' },
      ROLES.map(([v, t]) => reg(h('button', { type: 'button', role: 'radio', class: 'seg__b', 'data-k': 'role', 'data-v': v,
        onclick: () => pickRole(v) }, t)))));
  const roleSays = h('p', { class: 'look__says' });
  function pickRole(r, fromFrame) {
    role = r;
    if (!fromFrame && frame.contentWindow) frame.contentWindow.postMessage({ type: 'look:select', role: r }, '*');
    if (r === 'pictures') tab('pictures');
    paintBg(); mark();
  }
  onFrameMessage = (e) => {
    if (!frame.isConnected) { onFrameMessage = null; return; }
    if (e.source !== frame.contentWindow) return;
    const m = e.data || {};
    if (m.type === 'look:pick' && ROLES.some(([v]) => v === m.role)) pickRole(m.role, true);
    if (m.type === 'look:fitted') fitNote.textContent = /fitted to this look/.test(m.note || '') ? '' : (m.note || '');
  };
  const roleControls = () => {
    const swatch = (k, what) => (k === 'paper' || k === 'panel' ? swatchRow(k, what) : swatchRow(k, what, 'ink'));
    if (role === 'page') return [swatch('paper', 'Colour')];
    if (role === 'panel') return [swatch('panel', 'Colour')];
    if (role === 'ink') return [swatch('ink', 'Colour'), seg('body_size', 'Size', BODY_SIZES, Number)];
    if (role === 'head') return [swatch('head', 'Colour'), seg('head_size', 'Size', HEAD_SIZES, Number), seg('head_weight', 'Weight', HEAD_WEIGHTS, Number)];
    if (role === 'accent') return [swatch('accent', 'Colour')];
    return [h('p', { class: 'look__hint', text: `Now: ${picName(pick.pictures)}. Choose a style in the Pictures tab beside the preview.` })];
  };
  const paintBg = () => bgBox.replaceChildren(roleBar,
    (roleSays.replaceChildren(`${ROLE_SAYS[role]} `, h('span', { text: 'Click anything in the preview to change it.' })), roleSays),
    ...roleControls(),
    h('div', { class: 'look__bg' }, h('span', { class: 'look__bgk', text: 'Type' }),
      h('span', { class: 'seg', role: 'radiogroup', 'aria-label': 'Type' },
        [['theme', 'The theme’s faces'], ['brand', 'The brand’s faces']].map(([v, t]) => reg(h('button', { type: 'button', role: 'radio',
          class: 'seg__b', 'data-k': 'type', 'data-v': v, onclick: () => setLook('type', v === 'brand' ? 'brand' : '') }, t))))));
  // ---- brands: the preview's brand (gallery), and adding one (owner: "a loader for new branding to load into the system
  // later"). An added brand starts as a draft, seen only here; "Make live" offers it wherever a brand is chosen.
  const brandRow = gallery ? h('div', { class: 'look__brandrow' }) : null;
  const brandEd = h('div', { class: 'look__bed', hidden: true });
  const brandsNow = (list) => { brands = list || brands; document.dispatchEvent(new CustomEvent('ia:brands', { detail: { brands } })); };
  const setBrand = (v) => { if (v !== brand) dropColours(); brand = v; samples = {}; paintBrands(); paintBg(); paintPics(); mark(); show(); };
  let removing = false;
  function paintBrands() {
    paintBrandTiles();
    if (!brandRow) return;
    if (!brandList().some(([v]) => v === brand)) brand = 'nxt';
    const b = brands.find((x) => x.id === brand);
    const acts = [];
    if (b && !b.shipped && removing) {
      acts.push(h('span', { class: 'look__brandsay', text: `Remove ${b.short} for good? Work already made keeps its pages.` }),
        h('button', { type: 'button', class: 'look__link', onclick: async () => {
          try { const r = await api(`/api/brands/${encodeURIComponent(b.id)}`, { method: 'DELETE' }); removing = false; brandsNow(r.brands); toast(`${b.name} is removed`); setBrand('nxt'); }
          catch (e) { toast(`The brand was not removed: ${e.message}`); }
        } }, 'Remove'),
        h('button', { type: 'button', class: 'look__link', onclick: () => { removing = false; paintBrands(); } }, 'Keep it'));
    } else if (b && !b.shipped) {
      const live = b.status === 'live';
      acts.push(h('button', { type: 'button', class: 'look__link', onclick: () => openBrandEditor(b) }, 'Edit'),
        h('button', { type: 'button', class: 'look__link', onclick: async () => {
          try {
            const r = await api(`/api/brands/${encodeURIComponent(b.id)}`, { method: 'PUT', json: { live: !live } });
            brandsNow(r.brands); paintBrands();
            toast(live ? `${b.name} is a draft again: only this gallery shows it` : `${b.name} is live: every run and engagement can use it`);
          } catch (e) { toast(`That did not change: ${e.message}`); }
        } }, live ? 'Back to draft' : 'Make live'),
        h('button', { type: 'button', class: 'look__link', onclick: () => { removing = true; paintBrands(); } }, 'Remove'));
    }
    brandRow.replaceChildren(h('div', { class: 'look__bg' }, h('span', { class: 'look__bgk', text: 'Preview in' }),
      h('span', { class: 'seg', role: 'radiogroup', 'aria-label': 'Brand for the preview only' },
        brandList().map(([v, t]) => reg(h('button', { type: 'button', role: 'radio', class: 'seg__b', 'data-k': 'brand', 'data-v': v,
          onclick: () => { removing = false; setBrand(v); } }, t)))),
      h('button', { type: 'button', class: 'look__link', onclick: () => openBrandEditor(null) }, icon('plus', 'ic--sm'), 'Add a brand')),
    h('div', { class: 'look__bg' }, h('span', { class: 'look__brandsay', text: b && b.status === 'draft'
      ? `${b.short} is a draft: only this gallery offers it until you make it live.` : BRAND_SAYS }), ...acts));
    mark();
  }

  // the brand form: read a file (no model: colours and faces are counted, brands.extract), then confirm every field
  const BRAND_COLOURS = [['accent', 'Accent', 'Bars, rules and highlights'], ['second', 'Second colour', 'Links, kickers, the cool accent'],
    ['dark', 'Dark', 'Covers, bands and the rail'], ['paper', 'Page', 'The page behind everything'], ['ink', 'Text', 'Body text; left empty it is drawn from the dark']];
  function openBrandEditor(b) {
    const f = { ...(b ? b.core : {}) };
    f.extra = [...(f.extra || [])];
    let found = { colours: [], fonts: [] }, notes = [], logo = '';
    const say = h('p', { class: 'look__status', 'aria-live': 'polite' });
    const fileIn = h('input', { type: 'file', hidden: true, accept: '.pptx,.potx,.pdf,.png,.jpg,.jpeg,.webp,.svg' });
    const logoIn = h('input', { type: 'file', hidden: true, accept: '.svg' });
    fileIn.addEventListener('change', async () => {
      const file = fileIn.files[0]; fileIn.value = '';
      if (!file) return;
      say.textContent = `Reading ${file.name}…`;
      const fd = new FormData(); fd.append('file', file, file.name);
      try {
        const r = await fetch('/api/brands/extract', { method: 'POST', body: fd });
        const x = await r.json().catch(() => ({}));
        if (!r.ok) throw new Error(x.detail || `the file could not be read (${r.status})`);
        for (const k of ['name', 'accent', 'second', 'dark', 'paper', 'display', 'body']) if (x[k] && !(k === 'name' && f.name)) f[k] = x[k];
        if ((x.extra || []).length) f.extra = x.extra.slice(0, 3);
        if (x.logo_svg) logo = x.logo_svg;
        found = x.found || found; notes = x.notes || [];
        say.textContent = `Read from ${file.name}. Check each field, then save.`;
      } catch (e) { say.textContent = `That file was not read: ${e.message}`; }
      paint();
    });
    logoIn.addEventListener('change', async () => {
      const file = logoIn.files[0]; logoIn.value = '';
      if (file) { logo = await file.text(); paint(); }
    });
    const text = (k, what, ph) => h('label', { class: 'look__bf' }, h('span', { class: 'look__bgk', text: what }),
      h('input', { class: 'look__hex look__btext', type: 'text', value: f[k] || '', placeholder: ph || '', maxlength: '60',
        oninput: (e) => { f[k] = e.target.value; } }));
    const colour = (k, what, hint, get = () => f[k], put = (v) => { f[k] = v; }) => {
      const chip = h('span', { class: 'look__bchip', style: `background:${get() || 'transparent'}`, 'aria-hidden': 'true' });
      const inp = h('input', { class: 'look__hex', type: 'text', maxlength: '7', spellcheck: 'false', placeholder: '#RRGGBB',
        'aria-label': `${what}: #RRGGBB`, value: get() || '' });
      const set = (v) => {
        if (v && !HEX.test(v)) { inp.setAttribute('aria-invalid', 'true'); return; }
        inp.removeAttribute('aria-invalid');
        const c = v ? `#${v.replace('#', '').toUpperCase()}` : '';
        put(c); inp.value = c; chip.style.background = c || 'transparent';
      };
      inp.addEventListener('change', () => set(inp.value.trim()));
      return h('div', { class: 'look__bg' }, h('span', { class: 'look__bgk', text: what, title: hint }), chip, inp,
        found.colours.length ? h('span', { class: 'look__sw' }, found.colours.map((c) => h('button', { type: 'button', class: 'look__swb',
          style: `background:${c}`, title: c, 'aria-label': `${what}: ${c}`, onclick: () => set(c) }))) : null);
    };
    const face = (k, what) => h('div', { class: 'look__bg' }, text(k, what, 'A Google Fonts family, e.g. Montserrat'),
      found.fonts.map((n) => h('button', { type: 'button', class: 'look__link', onclick: () => { f[k] = n; paint(); } }, n)));
    const caps = h('button', { type: 'button', role: 'switch', class: 'look__switch', 'aria-checked': String(!!f.title_caps),
      onclick: () => { f.title_caps = !f.title_caps; caps.setAttribute('aria-checked', String(f.title_caps)); } },
      h('span', { class: 'look__knob', 'aria-hidden': 'true' }), h('span', { text: 'Titles in capitals' }));
    const lock = (i) => h('input', { class: 'look__hex look__btext', type: 'text', maxlength: '40', value: (f.lockup || [])[i] || '',
      placeholder: i ? 'Second line (optional)' : 'The name as the mark shows it', 'aria-label': `Wordmark line ${i + 1}`,
      oninput: (e) => { f.lockup = [...(f.lockup || ['', ''])]; f.lockup[i] = e.target.value; } });
    const save = h('button', { type: 'button', class: 'btn btn--accent', onclick: async () => {
      if (!String(f.name || '').trim() || !HEX.test(f.accent || '')) { say.textContent = 'A brand needs a name and an accent colour.'; return; }
      save.disabled = true; say.textContent = 'Saving and fetching its faces…';
      try {
        const core = { ...f, extra: (f.extra || []).filter((x) => HEX.test(x || '')), lockup: (f.lockup || []).filter((x) => String(x).trim()) };
        if (logo) core.logo_svg = logo;
        const r = await api('/api/brands', { method: 'POST', json: { core, id: b ? b.id : '' } });
        const fresh = await api('/api/design/looks').catch(() => null);
        if (fresh) { d.swatches = fresh.swatches; d.ink_swatches = fresh.ink_swatches; }
        brandsNow(r.brands);
        brandEd.hidden = true;
        toast(`${r.brand.name} is kept as a draft. Preview it in any deliverable, then make it live.`);
        setBrand(r.brand.id);
      } catch (e) { say.textContent = `The brand was not kept: ${e.message}`; }
      save.disabled = false;
    } }, icon('check', 'ic--sm'), b ? 'Save and preview' : 'Save as a draft and preview');
    function paint() {
      brandEd.replaceChildren(
        h('div', { class: 'look__row' }, h('p', { class: 'look__bh', text: b ? `Edit ${b.name}` : 'Add a brand' }),
          h('button', { type: 'button', class: 'btn btn--quiet', onclick: () => fileIn.click() }, icon('upload', 'ic--sm'), 'Read from a file')),
        h('p', { class: 'look__hint', text: 'A PowerPoint template, a PDF brand guide, a logo or a picture. The colours and faces it uses are counted on this machine; nothing is kept until you save.' }),
        fileIn, logoIn,
        h('div', { class: 'look__bgrid' }, text('name', 'Name', 'e.g. Acme Transit'), text('short', 'Short name', 'Shown on tiles and lists')),
        ...BRAND_COLOURS.map(([k, w, hint]) => colour(k, w, hint)),
        colour('extra0', 'More colours', 'Chart and picture colours', () => f.extra[0], (v) => { f.extra[0] = v; }),
        colour('extra1', '', '', () => f.extra[1], (v) => { f.extra[1] = v; }),
        face('display', 'Headings'), face('body', 'Body'),
        h('div', { class: 'look__bg' }, caps),
        h('div', { class: 'look__bg' }, h('span', { class: 'look__bgk', text: 'Logo' }),
          logo ? h('img', { class: 'look__blogo', alt: 'The logo as read', src: `data:image/svg+xml;charset=utf-8,${encodeURIComponent(logo)}` })
            : (b && b.core.has_logo ? h('span', { class: 'look__brandsay', text: 'The saved logo is kept.' }) : null),
          h('button', { type: 'button', class: 'look__link', onclick: () => logoIn.click() }, logo ? 'Another SVG' : 'Choose an SVG logo'),
          logo ? h('button', { type: 'button', class: 'look__link', onclick: () => { logo = ''; paint(); } }, 'No logo') : null),
        logo ? null : h('div', { class: 'look__bgrid' }, lock(0), lock(1)),
        notes.length ? h('ul', { class: 'look__bnotes' }, notes.map((n) => h('li', { text: n }))) : null,
        say,
        h('div', { class: 'look__row' }, save, h('button', { type: 'button', class: 'btn btn--quiet', onclick: () => { brandEd.hidden = true; } }, 'Cancel')));
    }
    paint();
    brandEd.hidden = false;
    brandEd.scrollIntoView({ block: 'nearest' });
  }

  // ---- sample pictures, drawn on this machine in this look, each matching its slide ----
  const drawBtn = h('button', { type: 'button', class: 'btn', onclick: async () => {
    drawBtn.disabled = true;
    const want = JSON.stringify([pick, brand, kind]);
    const slots = slotsOf();
    for (const [i, k] of slots.entries()) {
      if (samples[k]) continue;
      status.textContent = `Drawing picture ${i + 1} of ${slots.length} on this machine, about 45 seconds each.`;
      let r;
      try {
        r = await api('/api/design/sample', { method: 'POST', json: { brand, theme: pick.theme, pictures: pick.pictures, subject: k, look: pick.look } });
      } catch { status.textContent = 'The picture engine did not answer. Try again in a moment.'; break; }
      if (JSON.stringify([pick, brand, kind]) !== want) break;      // the look changed meanwhile
      if (!r.name) { status.textContent = 'This style has no pictures: the pages carry type only.'; break; }
      samples[k] = r.name;
      show();
      if (i === slots.length - 1) status.textContent = 'Every picture in the preview is now drawn in this look, each matching its slide.';
    }
    drawBtn.disabled = false;
  } }, icon('image', 'ic--sm'), 'Draw sample pictures');

  // ---- defaults: per deliverable ----
  const savedEl = h('p', { class: 'look__saved' });
  const put = async (json, said) => {
    try {
      const r = await api('/api/design/defaults', { method: 'PUT', json });
      defs = { ...(r.defaults || {}) };
      if (said) toast(said);
      paintKinds();
      mark();
      return true;
    } catch (e) { toast(`The default was not kept: ${e.message}`); return false; }
  };
  function paintSaved() {
    const x = defs[kind];
    savedEl.replaceChildren(...(x ? [`New ${kindsWord()} start with ${summary(x)}, in each run’s brand. `,
      h('button', { type: 'button', class: 'look__link', onclick: () => put({ kind }, `New ${kindsWord()} start with the brand standard again`) }, 'Clear')]
      : [`No default is set for ${kindsWord()}, so they start with the brand standard.`]));
  }
  const sw = h('button', { type: 'button', role: 'switch', class: 'look__switch', 'aria-checked': 'false',
    onclick: () => { saveDefault = !saveDefault; sw.setAttribute('aria-checked', String(saveDefault)); } },
    h('span', { class: 'look__knob', 'aria-hidden': 'true' }), h('span', { text: 'Also make it the default for new work of this kind' }));
  const allBtn = gallery ? h('button', { type: 'button', class: 'btn btn--quiet',
    onclick: () => put({ kind: '*', theme: pick.theme, pictures: pick.pictures, look: pick.look }, 'Every deliverable now starts with this look') },
    'Set for every deliverable') : null;

  // ---- the deliverable list (gallery) ----
  const kindBox = h('nav', { class: 'look__kinds', 'aria-label': 'Deliverables' });
  function paintKinds() {
    if (!gallery) return;
    const groups = [];
    kinds.forEach((k) => { let g = groups.find((x) => x.name === k.group); if (!g) groups.push(g = { name: k.group, items: [] }); g.items.push(k); });
    kindBox.replaceChildren(...groups.map((g) => [h('p', { class: 'look__g', text: g.name }),
      ...g.items.map((k) => h('button', { type: 'button', class: 'look__kind', 'aria-current': k.id === kind ? 'true' : null,
        onclick: () => { kind = k.id; pick = startFor(kind); samples = {}; role = 'page'; paintKinds(); paintBg(); paintPics(); mark(); show(); } },
        h('span', { class: 'look__kindn', text: k.label }),
        h('span', { class: 'look__kinds2', text: defs[k.id] ? summary(defs[k.id]) : 'Brand standard' })))]).flat());
  }

  const useBtn = h('button', { class: 'btn btn--accent', type: 'button', onclick: async () => {
    if (gallery) {
      await put({ kind, theme: pick.theme, pictures: pick.pictures, look: pick.look }, `New ${kindsWord()} will start with this look`);
      return;
    }
    if (saveDefault) await put({ kind, theme: pick.theme, pictures: pick.pictures, look: pick.look }, `New ${kindsWord()} will start with this look`);
    opts.onUse({ theme: pick.theme, pictures: pick.pictures, look: { ...pick.look }, brand });
    closeSheet();
  } }, icon('check', 'ic--sm'), h('span', { text: '' }));

  paintKinds();
  paintBg();
  paintPics();
  paintBrands();
  // (3 Dec) the column shows the page themes or the picture styles, one click apart; each tab names the current choice
  const themeSec = h('section', { role: 'tabpanel' }, themeBox);
  const picSec = h('section', { role: 'tabpanel', hidden: true },
    h('p', { class: 'look__hint', text: 'Any picture style goes with any theme. “The theme’s own” draws the picture the theme directs.' }), picBox);
  const tabT = h('button', { type: 'button', role: 'tab', class: 'look__tab', 'aria-selected': 'true', onclick: () => tab('theme') });
  const tabP = h('button', { type: 'button', role: 'tab', class: 'look__tab', 'aria-selected': 'false', onclick: () => tab('pictures') });
  const tabBar = h('div', { class: 'look__tabs', role: 'tablist', 'aria-label': 'Choose' }, tabT, tabP);
  function tab(which) {
    const p = which === 'pictures';
    tabT.setAttribute('aria-selected', String(!p)); tabP.setAttribute('aria-selected', String(p));
    themeSec.hidden = p; picSec.hidden = !p;
    tabBar.parentElement && (tabBar.parentElement.scrollTop = 0);
  }
  paintTabs = () => {
    const own = pick.theme === d.default_theme && brand !== 'theme' ? `${brandShort()} standard` : themeName(pick.theme);
    tabT.replaceChildren(h('span', { class: 'look__tabk', text: 'Page theme' }), h('span', { class: 'look__tabv', text: own }));
    tabP.replaceChildren(h('span', { class: 'look__tabk', text: 'Pictures' }), h('span', { class: 'look__tabv', text: picName(pick.pictures) }));
  };
  const body = h('div', { class: `look${gallery ? ' look--gallery' : ''}` },
    gallery ? kindBox : null,
    h('div', { class: 'look__pick' }, tabBar, themeSec, picSec),
    h('div', { class: 'look__view' },
      h('div', { class: 'look__bar' },
        h('div', { class: 'look__row' }, nowEl, drawBtn),
        brandRow, brandEd, bgBox, fitNote, status,
        h('div', { class: 'look__row look__row--def' }, gallery ? allBtn : sw, savedEl)),
      frame));
  openSheet({ title: 'Looks', size: 'look', body, actions: [useBtn],
    sub: gallery ? 'Every deliverable in any theme, picture style and colours; set the look each one starts with'
      : 'This work in any page theme, picture style and colours, before it starts' });
  mark();
  show();
}
