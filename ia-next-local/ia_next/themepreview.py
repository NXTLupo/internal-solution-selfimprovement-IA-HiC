"""The theme preview page: every deliverable in every Hallmark theme, brand and picture style (2 Dec 2026).

One page, built from ia_next/materials.py, the theme kits (ia_next/hallmark/kits/) and the brand logos (deck.brand_kit).
The app serves it at /design/ for the plan card's Look picker (owner, 2 Dec: "I want to be able to hand select (and give
the user the ability to hand select) any image style with any theme! And have a preview so they see what that looks
like prior to committing"); scripts/materials_gallery.py writes the same page to a folder for review. It reads its kits
from kits/, Hallmark's reference pictures from hallmark/ and drawn pictures from pictures/, relative to itself.
Query parameters pick what shows: view, theme, deliv, brand, type, fit, kit, world; bare=1 hides the controls; only=
limits the one-theme view to some deliverables (cover,ins,jm,info,rep,per,gap,sg,mm,proto,chr); sample= puts the pictures
drawn for the preview in their slots (key:name, comma separated); SUBJECTS says what each slot's picture shows. Nothing here calls a model.
"""
import json
import os
import re

from . import materials, worlds

# The picture in each specimen slot shows what that slot's own text is about (owner, 2 Dec: "in the examples make sure
# the images match the content so that the AI doesn't get confused when ACTUALLY responding and generating images on the
# fly with few shot"). key: (the slide the picture sits on, what the picture shows). The proof scripts, the gallery and
# the plan card's sample pictures all draw these, through the product's own deckstudio.picture_request.
SUBJECTS = {
    "cover": ("Deck cover: New riders give up at the ticket machine, before the first trip",
              "a row of self-service ticket machines in a rail station ticket hall, the fare zone map hung on the far wall away from the machines"),
    "info": ("Infographic: Six fixes for a rider's first week",
             "a station ticket machine with the fare zone printed on a panel beside its touch screen"),
    "per": ("Persona: Dana, a new commuter who has not used rail in years",
            "one commuter at a station ticket machine, looking up at the screen, a bag over one shoulder"),
}

PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Page materials: every deliverable in every theme</title>
<style>
*{box-sizing:border-box}
body{margin:0;font:15px/1.5 Archivo,system-ui,sans-serif;background:#EDEDE8;color:#141414}
.bar{position:sticky;top:0;z-index:5;display:flex;flex-wrap:wrap;gap:10px 18px;align-items:end;padding:12px 24px;background:#0D0D0D;color:#fff}
.bar h1{font:600 17px/1.2 Archivo,sans-serif;margin:0 12px 6px 0}
.bar label{display:grid;gap:3px;font-size:12px;color:#bbb}
.bar select{font:inherit;font-size:14px;min-height:34px;padding:4px 10px;background:#1c1c1c;color:#fff;border:1px solid #444;border-radius:3px}
.bar .cp{display:flex;gap:6px;align-items:center}
.bar input[type=color]{width:46px;height:34px;padding:3px;border:1px solid #444;border-radius:3px;background:#1c1c1c;cursor:pointer}
.bar .cx{font:inherit;font-size:13px;min-height:34px;padding:4px 10px;background:#1c1c1c;color:#bbb;border:1px solid #444;border-radius:3px;cursor:pointer}
.bar .cx[aria-pressed=true]{color:#fff;border-color:#B8B800}
.bar .cnote{margin:0 0 8px;font-size:13px;color:#ccc;max-width:420px}
.note{padding:14px 24px 0;max-width:1100px;color:#444;margin:0}
.meta{display:grid;grid-template-columns:minmax(0,1fr) 300px;gap:24px;padding:18px 24px 0;align-items:start}
.meta h2{font:600 26px/1.15 Archivo,sans-serif;margin:0 0 6px}
.meta p{margin:0 0 6px;max-width:80ch}
.meta small{color:#555}
.meta figure{margin:0}.meta figure img{width:100%;display:block;border:1px solid #ccc}.meta figcaption{font-size:12px;color:#555;margin-top:4px}
.grid{display:grid;gap:22px;padding:22px 24px 60px}
.grid.one{grid-template-columns:repeat(auto-fill,minmax(600px,1fr))}
.grid.all{grid-template-columns:repeat(auto-fill,minmax(390px,1fr))}
.cell h3{font:600 14px/1.3 Archivo,sans-serif;margin:0 0 6px;display:flex;justify-content:space-between;gap:10px}
.cell h3 span{font-weight:400;color:#555}
.cell h3 a{color:inherit}
.wrap{position:relative;width:100%;aspect-ratio:16/9;overflow:hidden;border:1px solid #cfcfc8;background:#fff}
.stage{position:absolute;left:0;top:0;width:1280px;height:720px;transform-origin:0 0}

/* ---- the specimens: every colour, face, corner, rule and shadow is a theme token ---------------------------- */
.stage{background:var(--color-paper);color:var(--color-ink);font-family:var(--font-body);font-size:17px;line-height:1.5;overflow:hidden;
  --r:var(--radius-card,4px);--hair:var(--rule-hair,1px);--a2:var(--color-accent-2,var(--color-ink-2,var(--color-ink)));--p2:var(--color-paper-2,var(--color-paper));--p3:var(--color-paper-3,var(--p2));--rule:var(--color-rule,currentColor);--muted:var(--color-muted,var(--color-ink))}
.stage *{margin:0}
.d{font-family:var(--font-display);font-weight:var(--display-weight,600);letter-spacing:var(--tracking-display,-0.01em);line-height:1.06;text-wrap:balance}
[data-class=display-condensed] .d,[data-class=display-heavy] .d,[data-class=pixel] .d{text-transform:uppercase;line-height:.98}
[data-class=display-condensed]{--k:1.3}
[data-class=pixel]{--k:.62}[data-class=pixel] .d{line-height:1.2}
[data-class=blackletter]{--k:1.1}[data-class=display-heavy]{--k:.86}[data-class=mono]{--k:.84}
.lab{font-size:14px;font-weight:500;color:var(--muted)}
.mark{font:700 15px/1 var(--font-body);letter-spacing:.02em}
.pad{position:absolute;inset:0;padding:56px 64px;display:flex;flex-direction:column}
.foot{margin-top:auto;display:flex;justify-content:space-between;align-items:end;font-size:14px;color:var(--muted)}
.card{background:var(--p2);border:var(--hair) solid var(--rule);border-radius:var(--r);box-shadow:var(--shadow-card,none);padding:20px}
.pic{background:var(--p3);border-radius:var(--r);overflow:hidden;position:relative}
.pic img{width:100%;height:100%;object-fit:cover;display:block}
.nopic{width:100%;height:100%;min-height:120px;display:grid;place-items:center;padding:16px;box-sizing:border-box;text-align:center;font:500 13px/1.45 var(--font-body);color:var(--color-muted);border:1px dashed var(--color-rule)}
.dot{display:inline-block;width:10px;height:10px;border-radius:50%;background:var(--color-accent);margin-right:8px}
.at{color:var(--color-accent-text)}
.pill{display:inline-block;padding:9px 18px;border-radius:var(--radius-pill,999px);background:var(--color-accent);color:var(--color-on-accent);font-weight:600;font-size:15px}
.q{font-family:var(--font-display);font-weight:var(--display-weight,500);font-size:calc(27px*var(--k,1));line-height:1.25}
.src{font-size:13px;color:var(--muted)}
/* posture: how much of a page the signal may take */
.cover .band{position:absolute;left:0;top:0;bottom:0;width:16px;background:var(--color-accent)}
[data-posture=committed] .cover .band{width:44%;left:auto;right:0}
[data-posture=full-palette] .cover .band{width:44%;left:auto;right:0;background:linear-gradient(var(--color-accent) 0 50%,var(--a2) 50% 100%)}
[data-posture=drenched] .cover{background:var(--color-accent);color:var(--color-on-accent)}
[data-posture=drenched] .cover .band{display:none}
[data-posture=drenched] .cover .lab,[data-posture=drenched] .cover .foot{color:inherit}
.cover .pic{position:absolute;right:64px;top:92px;width:400px;height:500px}
[data-posture=restrained] .cover .pic{right:64px}
.cover h2{font-size:calc(68px*var(--k,1));max-width:640px}
.cover p.sub{font-size:21px;max-width:560px;margin-top:22px;color:var(--color-ink-2,inherit)}
[data-posture=drenched] .cover p.sub{color:inherit}
.ins h2{font-size:calc(42px*var(--k,1));max-width:1000px}
.ins .cols{display:grid;grid-template-columns:1.15fr 1fr;gap:36px;margin-top:34px;flex:1;min-height:0}
.ins li{list-style:none;padding:14px 0;border-top:var(--hair) solid var(--rule);font-size:19px}
.ins .take{margin-top:18px;padding:14px 18px;background:var(--color-accent);color:var(--color-on-accent);border-radius:var(--r);font-weight:600}
.jm h2{font-size:calc(34px*var(--k,1))}
.jm .phases{display:grid;grid-template-columns:repeat(5,1fr);gap:10px;margin-top:22px}
.jm .ph{padding:10px 14px;background:var(--color-ink);color:var(--color-paper);border-radius:var(--r);font-weight:600;font-size:16px}
[data-posture=drenched] .jm .ph,[data-posture=full-palette] .jm .ph{background:var(--color-accent);color:var(--color-on-accent)}
.jm .row{display:grid;grid-template-columns:repeat(5,1fr);gap:10px;margin-top:10px}
.jm .c{padding:14px 16px;font-size:16px;line-height:1.4;background:var(--p2);border:var(--hair) solid var(--rule);border-radius:var(--r);min-height:112px}
.jm .c b{display:block;font-size:12.5px;color:var(--muted);font-weight:500;margin-bottom:3px}
.jm svg{display:block;width:100%;height:132px;margin-top:10px}
.info{display:grid;grid-template-columns:400px 1fr}
.info .left{background:var(--color-ink);color:var(--color-paper);padding:52px 40px;display:flex;flex-direction:column;gap:18px}
[data-posture=drenched] .info .left,[data-posture=committed] .info .left{background:var(--color-accent);color:var(--color-on-accent)}
.info .left h2{font-size:calc(44px*var(--k,1))}
.info .left .pic{flex:1;min-height:0;background:color-mix(in srgb,currentColor 12%,transparent)}
.info .tiles{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;padding:44px 40px;align-content:center}
.info .tile{display:grid;gap:6px;align-content:start;padding:18px;border-top:3px solid var(--color-ink);font-size:15px;line-height:1.4}
.info .tile:nth-child(3n+2){border-top-color:var(--color-accent)}
[data-posture=full-palette] .info .tile:nth-child(3n){border-top-color:var(--a2)}
.info .tile strong{font-family:var(--font-display);font-weight:var(--display-weight,600);font-size:calc(21px*var(--k,1));line-height:1.15}
.rep .head{display:flex;justify-content:space-between;padding-bottom:14px;border-bottom:var(--hair) solid var(--rule);font-size:14px;color:var(--muted)}
.rep h2{font-size:calc(46px*var(--k,1));max-width:900px;margin-top:30px}
.rep .stand{font-size:20px;max-width:760px;margin-top:14px;color:var(--color-ink-2,inherit)}
.rep .body{display:grid;grid-template-columns:minmax(0,640px) 1fr;gap:48px;margin-top:28px}
.rep .body p{margin-bottom:14px;font-size:18px}
.rep table{width:100%;border-collapse:collapse;font-size:16px;align-self:start}
.rep th,.rep td{text-align:left;padding:13px 10px;border-bottom:var(--hair) solid var(--rule)}
.rep th{font-weight:600;color:var(--muted);font-size:13px}
.per{display:grid;grid-template-columns:360px 1fr;gap:44px}
.per .pic{height:100%}
.per h2{font-size:calc(48px*var(--k,1))}
.per .two{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-top:22px}
.per .card h4{font-size:14px;color:var(--muted);font-weight:500;margin-bottom:6px}
.per .card{font-size:15.5px;line-height:1.45}
.gap h2{font-size:calc(40px*var(--k,1));max-width:980px}
.gap table{width:100%;border-collapse:separate;border-spacing:0 8px;margin-top:24px;font-size:15.5px}
.gap th{text-align:left;font-size:13px;font-weight:500;color:var(--muted);padding:0 14px}
.gap td{padding:22px 14px;background:var(--p2);border-top:var(--hair) solid var(--rule);border-bottom:var(--hair) solid var(--rule)}
.gap td:first-child{font-weight:600;border-left:var(--hair) solid var(--rule);border-radius:var(--r) 0 0 var(--r)}
.gap td:last-child{border-right:var(--hair) solid var(--rule);border-radius:0 var(--r) var(--r) 0}
.gap .lvl{display:inline-block;padding:3px 10px;border-radius:var(--radius-pill,999px);font-size:13px;font-weight:600;border:var(--hair) solid currentColor}
.gap .lvl.hi{background:var(--color-accent);color:var(--color-on-accent);border-color:transparent}
.sg{display:grid;grid-template-columns:1fr 1fr;gap:44px;align-content:center}
.sg h2{font-size:calc(40px*var(--k,1));margin-bottom:8px}
.sg .fc{padding:34px;display:flex;flex-direction:column;gap:14px;min-height:330px;justify-content:center;font-size:19px}
.sg .fc .d{font-size:calc(27px*var(--k,1))}
.sg .opt{display:flex;gap:12px;align-items:center;padding:18px 18px;font-size:18px;border:var(--hair) solid var(--rule);border-radius:var(--r);margin-top:10px;font-size:16px}
.sg .opt.on{border-color:var(--color-accent-text);box-shadow:inset 0 0 0 1px var(--color-accent-text)}
.sg .opt i{width:18px;height:18px;border-radius:50%;border:2px solid var(--muted);flex:none}
.sg .opt.on i{border-color:var(--color-accent-text);background:radial-gradient(var(--color-accent-text) 0 45%,transparent 50%)}
.mm svg{width:100%;height:100%}
.mm text{font-family:var(--font-body);font-size:15px;fill:var(--color-ink)}
.mm .hub text{font-family:var(--font-display);font-weight:var(--display-weight,600);font-size:21px;fill:var(--color-on-accent)}
.proto{display:grid;grid-template-columns:230px 1fr}
.proto nav{background:var(--p2);border-right:var(--hair) solid var(--rule);padding:26px 20px;display:flex;flex-direction:column;gap:6px;font-size:15px}
.proto nav a{padding:9px 12px;border-radius:var(--r);color:inherit;text-decoration:none}
.proto nav a.on{background:var(--color-ink);color:var(--color-paper)}
.proto main{padding:34px 40px}
.proto h2{font-size:calc(32px*var(--k,1))}
.proto .list{margin-top:20px;border:var(--hair) solid var(--rule);border-radius:var(--r);overflow:hidden}
.proto .li{display:grid;grid-template-columns:1fr 170px 120px;gap:14px;padding:14px 18px;border-bottom:var(--hair) solid var(--rule);align-items:center;font-size:15.5px;background:var(--color-paper)}
.proto .li:last-child{border-bottom:0}
.proto .draft{margin-top:18px;padding:18px;border-radius:var(--r);background:var(--p3);font-size:15.5px}
.chr h2{font-size:calc(46px*var(--k,1));max-width:900px}
.chr .line{position:relative;margin-top:150px;display:grid;grid-template-columns:repeat(5,1fr);gap:18px;border-top:3px solid var(--color-ink);padding-top:26px}
.chr .ev{position:relative;font-size:17px;line-height:1.4}
.chr .ev:before{content:"";position:absolute;top:-36px;left:0;width:16px;height:16px;border-radius:50%;background:var(--color-paper);border:3px solid var(--color-ink)}
.chr .ev.key:before{background:var(--color-accent);border-color:var(--color-accent)}
.chr .ev strong{display:block;font-family:var(--font-display);font-weight:var(--display-weight,600);font-size:calc(25px*var(--k,1));line-height:1.15;margin-bottom:4px}
.orn{display:none;position:absolute}
.stage .pic img[data-own]{filter:none!important;mix-blend-mode:normal!important;opacity:1!important}
/* the logo: the brand's artwork at a fixed size; its colour is the brand's where it reads, else the surface's ink */
.logo{display:inline-flex;align-items:center;gap:10px;color:var(--color-logo,currentColor);vertical-align:middle;line-height:1}
.stage .logo svg{display:block;width:auto!important;height:22px!important;flex:none;margin:0!important;background:none!important;border:0!important;transform:none!important}
.stage .logo svg path{stroke:none!important;fill:currentColor!important}
.stage .logo svg rect{fill:none!important;stroke:currentColor!important;rx:0!important}
.stage .logo svg text{font-family:Poppins,Arial,sans-serif!important;fill:currentColor!important;text-transform:none!important;letter-spacing:0!important}
.stage .logo .nm{font:700 15px/1.1 Lato,sans-serif!important;text-transform:none!important;letter-spacing:0!important}
.stage .logo[data-brand=nu] svg{height:26px!important}.stage .logo[data-brand=deciem] svg{height:54px!important}
.logo .nm{font:700 15px/1.1 Lato,sans-serif;letter-spacing:0;text-transform:none;color:var(--color-ink)}
.foot .mark,.head .mark,nav .mark,.left .mark{font-size:0}
.info .left .logo,[data-posture=drenched] .cover .logo,.info .left .logo .nm{color:inherit}
.mmfoot{position:absolute;left:64px;right:64px;bottom:40px}
.per > div:last-child{display:flex;flex-direction:column}
.sg{grid-template-rows:1fr auto}.sg > .foot{grid-column:1 / -1}
body.bare .bar,body.bare .meta,body.bare .note{display:none}
.grid.pics{grid-template-columns:1fr}.strip{display:grid;grid-template-columns:repeat(3,1fr);gap:10px}.strip figure{margin:0}.strip img{width:100%;display:block}.strip figcaption{font-size:12px;opacity:.7}
</style><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Lato:wght@700&family=Poppins:wght@400;700&display=swap"></head><body>
<div class="bar"><h1>Page materials</h1>
<label>View<select id="view"><option value="one">One theme, every deliverable</option><option value="all">Every theme, one deliverable</option><option value="pics">Every picture style, as drawn</option></select></label>
<label>Theme<select id="theme"></select></label>
<label>Deliverable<select id="deliv"></select></label>
<label>Brand<select id="brand"></select></label>
<label>Type<select id="type"><option value="theme">The theme's faces</option><option value="brand">The brand's faces</option></select></label>
<label>Brand fit<select id="fit"><option value="stretch">Stretched: the theme keeps its paper</option><option value="strict">Strict: brand colours only</option></select></label>
<label>Detail<select id="kit"><option value="on">The theme's own surfaces and marks</option><option value="off">Colours and faces only</option></select></label>
<label>Pictures<select id="world"></select></label>
<label>Page background<span class="cp"><input type="color" id="paper" value="#ffffff" aria-label="Page background"><button type="button" class="cx" id="paperX" aria-pressed="true">Theme's own</button></span></label>
<label>Panel background<span class="cp"><input type="color" id="panel" value="#f2f1ea" aria-label="Panel background"><button type="button" class="cx" id="panelX" aria-pressed="true">Theme's own</button></span></label>
<p class="cnote" id="cnote" aria-live="polite"></p></div>
<p class="note">Fifty Hallmark themes, each re-inked in the brand's colours: surfaces keep the theme's lightness, corners, rules, shadows and faces, and every hue becomes the brand's. The deliverables are specimens with sample content, written for this preview. Pictures come from the picture-style proof round and appear once that style has been drawn.</p>
<div class="meta" id="meta"></div><div class="grid" id="grid"></div>
<script>
const T = __THEMES__, WORLDS = __WORLDS__, PICS = __PICS__;
const BRANDS = __BRANDNAMES__;
const $ = (id) => document.getElementById(id);
// a picture is asked for by name, so one drawn after this page was built still shows; a brand not drawn yet borrows NXT's
// a picture is asked for by name, so one drawn after this page was built still shows. Each missing file falls back to
// the next: the theme's own picture in this brand, then the picture style's in this brand, then NXT's.
let CUR = null;
const img = (srcs, own) => `<img src="${srcs[0]}" data-alts="${srcs.slice(1).join('|')}" ${own?'data-own="1"':''} alt="" loading="lazy" onerror="miss(this)">`;
function miss(i){ const alts = (i.dataset.alts||'').split('|').filter(Boolean);
  // (3 Dec) a slide whose picture is not drawn yet says so in the picture's place, naming the style, so choosing a
  // style always shows; the picture strips (view=pictures) still drop a missing one
  if (!alts.length){ if (i.closest('.strip')) { (i.closest('figure')||i).remove(); return; }
    const w = (WORLDS.find((x) => x.id === $('world').value) || {}).label || 'This picture style';
    const n = document.createElement('div'); n.className = 'nopic';
    n.textContent = `${w}: this picture is not drawn yet. Draw sample pictures draws it in this look.`;
    i.replaceWith(n); return; }
  i.dataset.alts = alts.slice(1).join('|'); delete i.dataset.own; i.dataset.borrowed = '1'; i.src = alts[0]; }
// sample=cover:look_x.png,info:look_y.png puts the pictures drawn for the plan card's preview in their own slots
const SUBJ = __SUBJECTS__;
const SAMPLE = Object.fromEntries((new URLSearchParams(location.search).get('sample') || '').split(',').map((x) => x.split(':'))
  .filter((x) => x.length === 2 && x[0] in SUBJ && /^[a-z0-9_-]+\.png$/.test(x[1])));
const pic = (key) => { const b = $('brand').value, w = $('world').value;
  const style = (x) => [`pictures/${b}_${x}_${key}.png`, `pictures/nxt_${x}_${key}.png`];
  if (SAMPLE[key]) return img([`pictures/${SAMPLE[key]}`, ...style(w === 'hallmark' ? 'architect-line' : w)], true);
  // the theme's own picture (worlds.HALLMARK); Brand standard has none, so it shows the default style
  if (w === 'hallmark') return CUR && CUR.id !== 'brand' ? img([`pictures/theme_${b}_${CUR.id}_${key}.png`, ...style('architect-line')], true) : img(style('architect-line'), false);
  return img(style(w), false); };
// the brand's own logo artwork, from the product (deck.brand_kit): NXT's wordmark, Northeastern's N with its name, DECIEM's lockup
const LOGOS = __LOGOS__;
const logo = () => `<span class="logo" data-brand="${$('brand').value}">${LOGOS[$('brand').value]}</span>`;
const foot = (what) => `<div class="foot"><span class="mark">${logo()}</span><span>${what}</span></div>`;
const D = {
 'Deck: cover': () => `<div class="pad cover"><div class="band"></div><p class="lab">Rider onboarding review</p>
   <h2 class="d" style="margin-top:120px">New riders give up at the ticket machine, before the first trip</h2>
   <p class="sub">What the interviews, the support log and the station walk-throughs say about the first week.</p>
   <div class="pic">${pic('cover')}</div>${foot('Prepared for the operations board')}</div>`,
 'Deck: insight slide': () => `<div class="pad ins"><p class="lab"><span class="dot"></span>The first week</p>
   <h2 class="d" style="margin-top:12px">The ticket machine asks for a fare zone that new riders cannot name</h2>
   <div class="cols"><ul><li>The zone map sits on the far wall, out of sight of the machine.</li><li>Station staff answer the same zone question through every morning peak.</li><li>Riders who ask a person finish the purchase; riders who do not walk away.</li></ul>
   <div><div class="card"><p class="q">"I stood there with people queuing behind me and I just left."</p><p class="src" style="margin-top:10px">Rider interview, Eastgate station (sample content)</p></div>
   <p class="take">Put the zone on the machine, where the question is asked.</p></div></div>${foot('Slide 4')}</div>`,
 'Journey map': () => `<div class="pad jm"><p class="lab">Journey map: a first-time rider, door to platform</p><h2 class="d" style="margin-top:6px">Confidence drops at the machine and returns only on the platform</h2>
   <div class="phases">${['Plan the trip','Arrive','Buy a ticket','Find the platform','Board'].map((p) => `<div class="ph">${p}</div>`).join('')}</div>
   <div class="row">${['Checks the route on a phone at home','Follows signs from the car park','Stops at the fare zone question','Reads the departures board','Waits behind the yellow line'].map((x) => `<div class="c"><b>Does</b>${x}</div>`).join('')}</div>
   <svg viewBox="0 0 1150 120" preserveAspectRatio="none"><path d="M40 40 C200 30 300 34 345 46 S520 110 575 104 S760 60 805 52 S1010 26 1110 22" fill="none" stroke="var(--color-ink)" stroke-width="3"/><circle cx="575" cy="104" r="9" fill="var(--color-accent)" stroke="var(--color-ink)" stroke-width="2"/></svg>
   <div class="row">${['Unsure which station entrance to use','The machines are past the gates sign','Zone names appear nowhere near the machine','Two boards show different platform numbers','No sign says which end the short train stops at'].map((x) => `<div class="c"><b>Pain</b>${x}</div>`).join('')}</div>${foot('Five phases, one persona')}</div>`,
 'Infographic': () => `<div class="info" style="position:absolute;inset:0"><div class="left"><p class="mark">${logo()}</p><h2 class="d">Six fixes for a rider's first week</h2><div class="pic">${pic('info')}</div></div>
   <div class="tiles">${[['Zone on the machine','The fare zone printed beside the screen.'],['One board','A single departures board per concourse.'],['A person at peak','Staff by the machines through the morning.'],['Car park signs','Signs that name the ticket hall, not the gates.'],['Short train mark','A platform mark where the short train stops.'],['First-week text','One message with the rider\'s own route.']].map((t) => `<div class="tile"><strong>${t[0]}</strong><span>${t[1]}</span></div>`).join('')}</div></div>`,
 'Report page': () => `<div class="pad rep"><div class="head"><span class="mark">${logo()}</span><span>Rider onboarding review</span></div>
   <h2 class="d">Riders who ask a person finish the purchase</h2><p class="stand">Station staff resolve the fare zone question in seconds. The machine never does, so the outcome of a first visit depends on who happens to be standing nearby.</p>
   <div class="body"><div><p>Three stations were walked at the morning peak. At each, the zone map hung away from the machines, and new riders turned to look for it with a queue forming behind them.</p><p>Where a member of staff stood by the machines, the same riders bought a ticket and went through the gates.</p><p class="q" style="margin:18px 0 6px">"Nobody tells you what zone you are in."</p><p class="src">Rider interview, Northfield station (sample content)</p></div>
   <table><tr><th>Station</th><th>Zone map</th><th>Staff at peak</th></tr><tr><td>Eastgate</td><td>Far wall</td><td>None</td></tr><tr><td>Northfield</td><td>Behind a pillar</td><td>One</td></tr><tr><td>Quay Road</td><td>Beside the machines</td><td>Two</td></tr></table></div>${foot('Page 3')}</div>`,
 'Persona': () => `<div class="pad per" style="display:grid"><div class="pic">${pic('per')}</div><div><p class="lab">Persona</p><h2 class="d" style="margin-top:6px">Dana, a new commuter who has not used rail in years</h2>
   <p class="q" style="margin-top:18px;font-size:23px">"I can work an airport. I could not work that machine."</p><p class="src" style="margin-top:6px">Rider interview (sample content)</p>
   <div class="two"><div class="card"><h4>Wants</h4>To buy the right ticket once and never think about it again.</div><div class="card"><h4>Stuck on</h4>Fare zones, and which of two boards to believe.</div><div class="card"><h4>Turns to</h4>Station staff first, the operator's app last.</div><div class="card"><h4>Would change</h4>The zone printed on the machine itself.</div></div>${foot('Persona 1 of 3')}</div></div>`,
 'Gap analysis': () => `<div class="pad gap"><p class="lab">Gap analysis</p><h2 class="d" style="margin-top:6px">The station answers questions the machine should answer first</h2>
   <table><tr><th>Moment</th><th>Today</th><th>What a rider needs</th><th>Gap</th></tr>
   <tr><td>Choosing a fare</td><td>A zone number the rider must already know</td><td>The zone shown for this station</td><td><span class="lvl hi">Wide</span></td></tr>
   <tr><td>Finding the platform</td><td>Two boards that can disagree</td><td>One board per concourse</td><td><span class="lvl hi">Wide</span></td></tr>
   <tr><td>Boarding</td><td>No mark for the short train</td><td>A platform mark and an announcement</td><td><span class="lvl">Moderate</span></td></tr>
   <tr><td>Planning at home</td><td>The app shows routes and fares</td><td>The same, with the station entrance</td><td><span class="lvl">Narrow</span></td></tr></table>${foot('Four moments, ranked')}</div>`,
 'Study guide': () => `<div class="pad sg" style="display:grid"><div><p class="lab">Study guide</p><h2 class="d">How fare zones work</h2><div class="card fc"><p class="lab">Flashcard</p><p class="d">What decides the price of a single ticket?</p><p>The zones the trip passes through, counted from the station where it starts.</p></div></div>
   <div><p class="lab" style="margin-top:52px">Check yourself</p><p class="d" style="font-size:calc(24px*var(--k,1));margin-top:6px">Where should a station show its own zone?</p>
   <div class="opt"><i></i>On the map by the entrance</div><div class="opt on"><i></i>On the ticket machine</div><div class="opt"><i></i>In the operator's app only</div><p style="margin-top:18px"><span class="pill">Check the answer</span></p></div>${foot('Card 3 of 12')}</div>`,
 'Mind map': () => `<div class="mm" style="position:absolute;inset:0;padding:30px"><svg viewBox="0 0 1220 660"><g fill="none" stroke="var(--color-rule,var(--color-ink))" stroke-width="2">
   <path d="M610 330 C480 330 470 150 350 150"/><path d="M610 330 C480 330 470 330 350 330"/><path d="M610 330 C480 330 470 510 350 510"/><path d="M610 330 C740 330 750 150 870 150"/><path d="M610 330 C740 330 750 330 870 330"/><path d="M610 330 C740 330 750 510 870 510"/></g>
   ${[[350,150,'Fare zones','end'],[350,330,'Ticket machines','end'],[350,510,'Station staff','end'],[870,150,'Departures boards','start'],[870,330,'Platform marks','start'],[870,510,'First-week messages','start']].map((n) => `<g><rect x="${n[3]==='end'?n[0]-210:n[0]}" y="${n[1]-24}" width="210" height="48" rx="6" fill="var(--color-paper-2,var(--color-paper))" stroke="var(--color-ink)" stroke-width="1.5"/><text x="${n[3]==='end'?n[0]-105:n[0]+105}" y="${n[1]+5}" text-anchor="middle">${n[2]}</text></g>`).join('')}
   <g class="hub"><rect x="470" y="290" width="280" height="80" rx="8" fill="var(--color-accent)"/><text x="610" y="337" text-anchor="middle">A rider's first week</text></g></svg></div><div class="mmfoot">${foot('Mind map')}</div>`,
 'Prototype screen': () => `<div class="proto" style="position:absolute;inset:0"><nav><p class="mark" style="margin-bottom:16px">${logo()}</p><a class="on">Stations</a><a>Rider questions</a><a>Signs</a><a>Messages</a></nav>
   <main><p class="lab">Stations</p><h2 class="d" style="margin-top:4px">Where riders ask for help</h2>
   <div class="list">${[['Eastgate','Fare zone','Open'],['Northfield','Platform boards','In review'],['Quay Road','Short train mark','Done']].map((r) => `<div class="li"><strong>${r[0]}</strong><span>${r[1]}</span><span class="at" style="font-weight:600">${r[2]}</span></div>`).join('')}</div>
   <div class="draft"><p class="lab" style="margin-bottom:6px">Draft from the assistant, based on the Eastgate support log</p>Put the zone label on machines 1 to 4 and move the wall map beside them.<p style="margin-top:12px"><span class="pill">Accept the draft</span></p></div></main></div>`,
 'Chronology': () => `<div class="pad chr"><p class="lab">Chronology</p><h2 class="d" style="margin-top:6px">How the fare zone question reached the board</h2>
   <div class="line">${[['Spring','Support log shows the same question at three stations',0],['Early summer','Station walk-throughs at the morning peak',0],['Midsummer','Rider interviews name the ticket machine',1],['Autumn','Zone labels trialled at Quay Road',0],['Winter','The board reviews the trial',1]].map((e) => `<div class="ev${e[2]?' key':''}"><strong>${e[0]}</strong>${e[1]}</div>`).join('')}</div>${foot('Sample content')}</div>`,
};
const NAMES = Object.keys(D);
function fonts(t){ for (const f of t.faces){ const id='f-'+f.replace(/\W/g,''); if (document.getElementById(id)) continue;
  for (const q of ['', ':wght@500;600;700', ':wght@800']){ const l=document.createElement('link'); l.rel='stylesheet'; l.id=id+q.replace(/\W/g,'');
    l.href='https://fonts.googleapis.com/css2?family='+encodeURIComponent(f).replace(/%20/g,'+')+q+'&display=swap'; document.head.append(l);} } }
// each theme's own kit (ia_next/hallmark/kits/<slug>.css): its surfaces, rules, marks and objects, on top of its tokens
const KITS = __KITS__;
function kit(t){ const id='k-'+t.id; if (!(KITS.includes(t.id) || new URLSearchParams(location.search).get('force')===t.id) || document.getElementById(id)) return;
  const l=document.createElement('link'); l.rel='stylesheet'; l.id=id; l.href='kits/'+t.id+'.css?'+Date.now(); document.head.append(l); }
const SLUG = {'Deck: cover':'cover','Deck: insight slide':'ins','Journey map':'jm','Infographic':'info','Report page':'rep','Persona':'per','Gap analysis':'gap','Study guide':'sg','Mind map':'mm','Prototype screen':'proto','Chronology':'chr'};
// the brand's faces (Type: the brand's) and the person's own backgrounds (paper=, panel=, from the plan card's Look),
// fitted by the app (/api/design/css) so the text re-fits to them; the static gallery has no app, so it shows the theme's
const BFACES = __BRANDFACES__;
let OVRS = {};
function cell(t, name, title){ const bt = $('type').value === 'brand';
  fonts(bt ? {faces: BFACES[$('brand').value]} : t); if ($('kit').value==='on') kit(t); CUR = t;
  const css = (OVRS[t.id] || t.css[$('brand').value][$('fit').value][$('type').value]).replace(/"/g, '&quot;');
  return `<div class="cell"><h3>${title}</h3><div class="wrap"><div class="stage" style="${css}" ${$('kit').value==='on'?`data-theme="${t.id}"`:''} data-s="${SLUG[name]}" data-posture="${t.posture}" data-class="${bt ? 'brand' : t.display}" data-band="${t.band}">${D[name]()}<i class="orn a"></i><i class="orn b"></i><i class="orn c"></i></div></div></div>`; }
function scale(){ document.querySelectorAll('.wrap').forEach((w) => { w.firstElementChild.style.transform = `scale(${w.clientWidth/1280})`; }); }
function draw(){
  const view=$('view').value, t=T.find((x) => x.id===$('theme').value), g=$('grid');
  $('theme').parentElement.hidden = view!=='one'; $('deliv').parentElement.hidden = view!=='all';
  if (view==='pics'){ const b=$('brand').value;
    $('meta').innerHTML = `<div><h2>Every picture style, drawn on this machine</h2><p>The local picture engine drew each style on the specimen pictures, each matching its own slide, in ${BRANDS[b]} colours. A style with no pictures here has not been drawn yet; reload as the round goes on.</p></div>`;
    g.className='grid pics'; g.innerHTML = WORLDS.map((w) => `<div class="cell"><h3>${w.label}</h3><div class="strip">${Object.keys(SUBJ).map((k) => `<figure><img src="pictures/${b}_${w.id}_${k}.png" alt="" loading="lazy" onerror="miss(this)"><figcaption>${SUBJ[k]}</figcaption></figure>`).join('')}</div></div>`).join('');
    return; }
  if (view==='one'){
    $('meta').innerHTML = `<div><h2>${t.label}</h2><p>${t.material}.</p><p><small>${t.genre}, ${t.posture}, ${t.band} paper, ${t.display.replace(/-/g,' ')}. Faces: ${t.faces.join(', ')}.</small></p><p><small><b>Pictures:</b> ${t.id === 'brand' ? 'the default line illustration' : 'Hallmark directs a photograph for this theme; it is drawn here as an illustration'}: ${t.pic[$('brand').value]}</small></p></div>
      ${t.id === 'brand' ? '' : `<figure><img src="hallmark/${t.id}.jpg" alt=""><figcaption>Hallmark's own page in ${t.label}, for comparison</figcaption></figure>`}`;
    const only = (new URLSearchParams(location.search).get('only') || '').split(',').filter(Boolean);
    g.className='grid one'; g.innerHTML = NAMES.filter((n) => !only.length || only.includes(SLUG[n])).map((n) => cell(t, n, `${n}`)).join('');
  } else {
    $('meta').innerHTML=''; g.className='grid all';
    g.innerHTML = T.map((x) => cell(x, $('deliv').value, `<a href="#" data-t="${x.id}">${x.label}</a><span>${x.genre}</span>`)).join('');
    g.querySelectorAll('a[data-t]').forEach((a) => a.addEventListener('click', (e) => { e.preventDefault(); $('theme').value=a.dataset.t; $('view').value='one'; draw(); scrollTo(0,0); }));
  }
  scale();
}
const groups = {}; T.forEach((t) => (groups[t.genre] = groups[t.genre] || []).push(t));
$('theme').innerHTML = Object.keys(groups).map((g) => `<optgroup label="${g}">${groups[g].map((t) => `<option value="${t.id}">${t.label}</option>`).join('')}</optgroup>`).join('');
$('deliv').innerHTML = NAMES.map((n) => `<option>${n}</option>`).join('');
$('world').innerHTML = `<option value="hallmark">The theme's own (Hallmark direction)</option>` + WORLDS.map((w) => `<option value="${w.id}">${w.label}</option>`).join('');
const Q = new URLSearchParams(location.search);
// (3 Dec) every brand, the added ones too, and the theme as drawn
$('brand').innerHTML = Object.entries(BRANDS).map(([v, n]) => `<option value="${v}">${n}</option>`).join('') + '<option value="theme">Theme’s own</option>';
['view','theme','deliv','brand','type','fit','kit','world'].forEach((id) => { if (Q.get(id)) $(id).value = Q.get(id); $(id).addEventListener('change', draw); });
if (Q.get('bare')) document.body.classList.add('bare');
addEventListener('resize', scale); draw();
// the person's look (owner, 2 Dec: "where do i change the colors?"; 3 Dec: "select regions, text, images, etc., by
// clicking on them, to be able to intelligently change their colors, type size and weight, and image styles"): the
// app fits each theme to it (/api/design/css), so text still reads and a colour that cannot carry it is moved; the
// static copy of this page has no app and says so. The Looks picker passes the whole look as look= (JSON), and in
// edit=1 a click picks the role of what was clicked and tells the picker (postMessage), which sends the changed look
// back the same way, so the preview changes in place.
const HEX6 = /^#?[0-9a-fA-F]{6}$/;
let OWN = {};
try { const j = JSON.parse(Q.get('look') || '{}'); if (j && typeof j === 'object') OWN = j; } catch {}
['paper', 'panel'].forEach((k) => { const v = Q.get(k); if (v && HEX6.test(v)) OWN[k] = '#' + v.replace('#', ''); });
const RULES = document.createElement('style'); RULES.id = 'lookrules'; document.head.appendChild(RULES);
const any = () => Object.keys(OWN).some((k) => OWN[k] && k !== 'type');
function syncBar(){ ['paper', 'panel'].forEach((k) => { if (OWN[k]) $(k).value = OWN[k].toLowerCase(); $(k + 'X').setAttribute('aria-pressed', String(!OWN[k])); }); }
async function refit(){
  const note = $('cnote');
  syncBar();
  if (!any()){ OVRS = {}; RULES.textContent = ''; note.textContent = ''; draw(); parent !== window && parent.postMessage({type: 'look:fitted', note: ''}, '*'); return; }
  const view = $('view').value, ids = view === 'one' ? [$('theme').value] : view === 'all' ? T.map((t) => t.id) : [];
  try {
    const got = await Promise.all(ids.map((id) => fetch('/api/design/css?' + new URLSearchParams({theme: id === 'brand' ? '' : id,
      brand: $('brand').value, look: JSON.stringify(OWN), type: $('type').value, fit: $('fit').value}))
      .then((r) => { if (!r.ok) throw new Error(String(r.status)); return r.json(); })));
    OVRS = Object.fromEntries(ids.map((id, i) => [id, got[i].css]));
    RULES.textContent = got.length ? got[0].rules : '';
    const g0 = got[0] || {}, moved = [];
    const same = (a, b) => String(a || '').replace('#', '').toUpperCase() === String(b || '').replace('#', '').toUpperCase();
    [['panel', 'Panels'], ['ink', 'Text'], ['head', 'Headings']].forEach(([k, w]) => { if (ids.length === 1 && OWN[k] && g0[k] && !same(OWN[k], g0[k])) moved.push(`${w} shown as ${g0[k]}`); });
    note.textContent = moved.length ? `${moved.join('; ')}, so they stay readable.` : 'Text colours fitted to this look.';
  } catch { OVRS = {}; RULES.textContent = ''; note.textContent = 'Own colours need the app: open this page at 127.0.0.1:9460/design/'; }
  draw();
  parent !== window && parent.postMessage({type: 'look:fitted', note: note.textContent}, '*');
}
['paper', 'panel'].forEach((k) => {
  $(k).addEventListener('change', () => { OWN[k] = $(k).value; refit(); });
  $(k + 'X').addEventListener('click', () => { delete OWN[k]; refit(); });
});
['view', 'theme', 'brand', 'type', 'fit'].forEach((id) => $(id).addEventListener('change', () => { if (any()) refit(); }));
if (any()) refit();

// ---- edit=1: click anything to pick what it is ----
const EDIT = !!Q.get('edit');
let SEL = Q.get('sel') || '';
const ROLE_NAME = {page: 'The page', panel: 'Panels', ink: 'Text', head: 'Headings', accent: 'Accent', pictures: 'Pictures'};
function colours(stage){
  const probe = (n) => { const i = document.createElement('i'); i.style.cssText = `display:none;color:var(${n})`; stage.appendChild(i); const c = getComputedStyle(i).color; i.remove(); return c; };
  return {paper: probe('--color-paper'), p2: probe('--color-paper-2'), p3: probe('--color-paper-3'), ink: probe('--color-ink'),
          accent: probe('--color-accent'), accentText: probe('--color-accent-text')};
}
const clear = (c) => !c || c === 'transparent' || /rgba\(.*,\s*0\)$/.test(c);
const ownText = (el) => [...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim());
// a click is on text only where it lands on the letters: a card's padding is the card, even when its text sits directly in it
const onText = (el, x, y) => x == null || [...el.childNodes].some((n) => {
  if (n.nodeType !== 3 || !n.textContent.trim()) return false;
  const r = document.createRange(); r.selectNodeContents(n);
  return [...r.getClientRects()].some((b) => x >= b.left - 2 && x <= b.right + 2 && y >= b.top - 2 && y <= b.bottom + 2);
});
function roleOf(el, C, stage, x, y){
  if (el.closest('.orn')) return 'page';
  if (el.closest('img,.pic,.nopic,figure')) return 'pictures';
  if (el.closest('h1,h2,h3,h4,.d')) return 'head';
  const cs = getComputedStyle(el);
  if (ownText(el) && onText(el, x, y)) return cs.color === C.accent || cs.color === C.accentText ? 'accent' : 'ink';
  for (let x = el; x && x !== stage; x = x.parentElement) {
    const xs = getComputedStyle(x), bg = xs.backgroundColor;
    if (x === el && (xs.borderTopColor === C.accent || xs.borderLeftColor === C.accent) && !el.textContent.trim()) return 'accent';
    if (clear(bg)) continue;
    if (bg === C.accent) return 'accent';
    if (bg === C.ink) return 'ink';
    if (bg === C.paper) return 'page';
    return 'panel';
  }
  return 'page';
}
function markRole(role){
  document.querySelectorAll('.lk-sel').forEach((x) => x.classList.remove('lk-sel'));
  if (!role) return;
  document.querySelectorAll('.stage').forEach((stage) => {
    const C = colours(stage);
    if (role === 'page') { stage.classList.add('lk-sel'); return; }
    stage.querySelectorAll('*').forEach((el) => {
      if (el.closest('.lk-sel') || el.closest('.orn')) return;
      if (role === 'pictures' ? el.matches('.pic,.nopic,figure') || (el.matches('img') && !el.closest('.pic,figure')) :
          role === 'head' ? el.matches('h1,h2,h3,h4,.d') :
          role === 'ink' || role === 'accent' ? (ownText(el) || !clear(getComputedStyle(el).backgroundColor) || !el.children.length) && roleOf(el, C, stage) === role && !el.closest('h1,h2,h3,h4,.d') :
          role === 'panel' ? ((bg) => !clear(bg) && ![C.paper, C.ink, C.accent].includes(bg))(getComputedStyle(el).backgroundColor) : false) el.classList.add('lk-sel');
    });
  });
}
if (EDIT) {
  const st = document.createElement('style');
  st.textContent = `.stage{cursor:pointer}.stage *{cursor:pointer}.lk-hov{outline:1px dashed #1E6FFF!important;outline-offset:2px}
.lk-sel{outline:2px solid #1E6FFF!important;outline-offset:2px}`;
  document.head.appendChild(st);
  let hov = null;
  document.addEventListener('mouseover', (e) => { const el = e.target.closest('.stage *, .stage'); if (hov) hov.classList.remove('lk-hov'); hov = el; if (el) el.classList.add('lk-hov'); });
  document.addEventListener('click', (e) => {
    const stage = e.target.closest('.stage'); if (!stage) return;
    e.preventDefault(); e.stopPropagation();
    SEL = roleOf(e.target, colours(stage), stage, e.clientX, e.clientY);
    markRole(SEL);
    parent.postMessage({type: 'look:pick', role: SEL, name: ROLE_NAME[SEL]}, '*');
  }, true);
  addEventListener('message', (e) => {
    const m = e.data || {};
    if (m.type === 'look:set') {
      OWN = m.look && typeof m.look === 'object' ? {...m.look} : {};
      if (m.world && m.world !== $('world').value) $('world').value = m.world;
      refit();
    } else if (m.type === 'look:select') { SEL = m.role || ''; markRole(SEL); }
  });
  const drawn = draw;
  draw = function(){ drawn(); if (SEL) markRole(SEL); };
  if (SEL) markRole(SEL);
}
</script></body></html>
"""

def data():
    """The page's data: themes with their fitted CSS per brand, the picture styles, kits on disk and brand logos."""
    from . import brands, deck
    B = tuple(brands.ids()) + (brands.PURE,)          # (3 Dec) every brand, the added ones too
    law = worlds.get(worlds.DEFAULT).get("law", "")
    themes = [{"id": materials.BRAND, "label": "Brand standard", "genre": "brand", "posture": "restrained", "band": "light",
               "display": "grotesk-sans", "material": "the brand's own pages, with no theme over them",
               "faces": sorted({materials._TOKENS[b]["font"][k] for b in B for k in ("display", "body")}),
               "pic": {b: law for b in B},
               "css": {b: {f: {"theme": materials.brand_css(b), "brand": materials.brand_css(b)} for f in ("stretch", "strict")}
                       for b in B}}]
    for t in materials.listing():
        themes.append(dict(t, faces=materials.faces(t["id"]), pic={b: materials.picture(t["id"], b)["law"] for b in B}, css={
            b: {f: {"theme": materials.css(t["id"], b, stretch=f == "stretch"), "brand": materials.css(t["id"], b, True, f == "stretch")}
                for f in ("stretch", "strict")} for b in B}))
    logos = {}
    for b in B:
        k = deck.brand_kit(b)
        m = re.sub(r'fill="#[0-9A-Fa-f]{6}"', 'fill="currentColor"', k["mark"])      # one colour, set by the surface
        logos[b] = m + (f'<span class="nm">{k["name"]}</span>' if b == "nu" else "")    # the N alone does not say the name
    kdir = os.path.join(materials.HERE, "kits")
    kits = sorted(n[:-4] for n in (os.listdir(kdir) if os.path.isdir(kdir) else []) if n.endswith(".css"))
    ws = [{"id": w["id"], "label": w["label"]} for w in worlds._CAT["worlds"] if w["id"] != worlds.NONE]
    return themes, ws, kits, logos


def page():
    from . import brands
    themes, ws, kits, logos = data()
    return (PAGE.replace("__THEMES__", json.dumps(themes, ensure_ascii=False)).replace("__WORLDS__", json.dumps(ws))
            .replace("__PICS__", "[]").replace("__SUBJECTS__", json.dumps({k: v[0] for k, v in SUBJECTS.items()}))
            .replace("__BRANDFACES__", json.dumps({b: sorted({materials._TOKENS[b]["font"][k] for k in ("display", "body", "mono")})
                                                   for b in materials._TOKENS}))
            .replace("__BRANDNAMES__", json.dumps({b: n for b, n in brands.names().items() if n}, ensure_ascii=False)).replace("__KITS__", json.dumps(kits)).replace("__LOGOS__", json.dumps(logos)))
