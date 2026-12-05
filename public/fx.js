'use strict';
/* Baobab Académie — icônes, motifs et moteur de mouvement */

/* ------------------------------------------------------------------ icônes */
const ICONS = {
  search: '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.6-3.6"/>',
  play: '<path d="M8 5v14l11-7z"/>',
  book: '<path d="M12 6.5C10 5 7 4.5 3.5 5v13c3.5-.5 6.5 0 8.5 1.5 2-1.5 5-2 8.5-1.5V5C17 4.5 14 5 12 6.5z"/><path d="M12 6.5v13"/>',
  file: '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5M9 13h6M9 17h4"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  users: '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c.5-3.5 3.2-5.5 6.5-5.5s6 2 6.5 5.5"/><path d="M16 4.7a3.5 3.5 0 0 1 0 6.6M18.5 14.8c1.8.7 2.8 2.3 3 4.2"/>',
  user: '<circle cx="12" cy="8" r="4"/><path d="M4 21c.6-4 3.9-6.5 8-6.5s7.4 2.5 8 6.5"/>',
  star: '<path d="m12 3 2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9z"/>',
  check: '<path d="m5 12.5 4.5 4.5L19 7.5"/>',
  arrow: '<path d="M5 12h14M13 6l6 6-6 6"/>',
  'arrow-ur': '<path d="M7 17 17 7M8 7h9v9"/>',
  down: '<path d="m6 9 6 6 6-6"/>',
  right: '<path d="m9 6 6 6-6 6"/>',
  left: '<path d="m15 6-6 6 6 6"/>',
  up: '<path d="M12 19V5M6 11l6-6 6 6"/>',
  dn: '<path d="M12 5v14M6 13l6 6 6-6"/>',
  award: '<circle cx="12" cy="9" r="6"/><path d="m8.6 14-1.6 7 5-3 5 3-1.6-7"/>',
  trophy: '<path d="M8 4h8v5a4 4 0 0 1-8 0z"/><path d="M8 6H4v1.5A3.5 3.5 0 0 0 8 11M16 6h4v1.5A3.5 3.5 0 0 1 16 11M12 13v4M8 21h8M10 17h4"/>',
  layers: '<path d="m12 3 9 4.5-9 4.5-9-4.5z"/><path d="m3 12 9 4.5 9-4.5"/><path d="m3 16.5 9 4.5 9-4.5"/>',
  laptop: '<rect x="4" y="5" width="16" height="11" rx="1.5"/><path d="M2 20h20"/>',
  square: '<path d="M4 4v16h16"/><path d="M4 9h5M4 14h3M9 20v-5M14 20v-3"/>',
  scissors: '<circle cx="6" cy="6" r="2.6"/><circle cx="6" cy="18" r="2.6"/><path d="M8 7.6 20 17M8 16.4 20 7"/>',
  utensils: '<path d="M6 3v7a2 2 0 0 0 2 2v9M10 3v7M6 3v7M14 21V3c3 1 5 4 5 8h-5"/>',
  sprout: '<path d="M12 21v-9"/><path d="M12 12c0-4-3-6-7-6 0 4 3 6 7 6z"/><path d="M12 14c0-3 2.5-5 6-5 0 3-2.5 5-6 5z"/>',
  trend: '<path d="m3 17 6-6 4 4 8-8"/><path d="M15 7h6v6"/>',
  wrench: '<path d="M15 4a4.5 4.5 0 0 0-4 6l-7 7a2 2 0 0 0 3 3l7-7a4.5 4.5 0 0 0 6-4l-3 3-3-1-1-3z"/>',
  sparkle: '<path d="M12 3c.6 4.5 3 6.9 8 7.5-5 .6-7.4 3-8 7.5-.6-4.5-3-6.9-8-7.5 5-.6 7.4-3 8-7.5z"/>',
  shoe: '<path d="M3 17v-4l4.5-1.5L10 14h5a6 6 0 0 1 6 6H3z"/><path d="M7.5 11.5 8 8h3"/>',
  chat: '<path d="M4 5h16v11H9l-5 4z"/><path d="M8 9.5h8M8 12.5h5"/>',
  megaphone: '<path d="M3 10v4l11 4V6z"/><path d="M14 8.5c3 .5 5 1.8 5 3.5s-2 3-5 3.5M6.5 14.5 8 19h3l-1.2-4"/>',
  palette: '<path d="M12 3a9 9 0 0 0 0 18c1.5 0 2-1 1.5-2.2-.5-1.1.2-2.3 1.6-2.3H18a3 3 0 0 0 3-3C21 7 17 3 12 3z"/><circle cx="7.5" cy="11" r="1"/><circle cx="10" cy="7" r="1"/><circle cx="15" cy="7.5" r="1"/>',
  menu: '<path d="M4 7h16M4 12h16M4 17h10"/>',
  x: '<path d="M6 6l12 12M18 6 6 18"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  logout: '<path d="M9 4H5a1 1 0 0 0-1 1v14a1 1 0 0 0 1 1h4"/><path d="m16 8 4 4-4 4M20 12H9"/>',
  dash: '<rect x="3" y="3" width="7.5" height="9" rx="1.5"/><rect x="13.5" y="3" width="7.5" height="5" rx="1.5"/><rect x="13.5" y="11" width="7.5" height="10" rx="1.5"/><rect x="3" y="15" width="7.5" height="6" rx="1.5"/>',
  card: '<rect x="2.5" y="5" width="19" height="14" rx="2.5"/><path d="M2.5 10h19M6.5 15h3"/>',
  gear: '<circle cx="12" cy="12" r="3"/><path d="M12 2.5v3M12 18.5v3M2.5 12h3M18.5 12h3M5.3 5.3l2.1 2.1M16.6 16.6l2.1 2.1M18.7 5.3l-2.1 2.1M7.4 16.6l-2.1 2.1"/>',
  shield: '<path d="M12 3 5 6v5.5c0 4.5 3 8 7 9.5 4-1.5 7-5 7-9.5V6z"/><path d="m9 12 2.2 2.2L15.5 10"/>',
  phone: '<rect x="7" y="2.5" width="10" height="19" rx="2.5"/><path d="M11 18.5h2"/>',
  cap: '<path d="m2 9 10-5 10 5-10 5z"/><path d="M6 11.5V16c0 1.5 3 3 6 3s6-1.5 6-3v-4.5M22 9v6"/>',
  lock: '<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>',
  globe: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18"/>',
  upload: '<path d="M12 16V4M7 9l5-5 5 5M4 17v3h16v-3"/>',
  edit: '<path d="M4 20h4L19 9l-4-4L4 16z"/><path d="m13 7 4 4"/>',
  trash: '<path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v6M14 11v6"/>',
  print: '<path d="M7 8V3h10v5M6 17H4V9h16v8h-2"/><rect x="7" y="14" width="10" height="7"/>',
  mail: '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3.5 7 8.5 6 8.5-6"/>',
  pin: '<path d="M12 21s7-6 7-11a7 7 0 0 0-14 0c0 5 7 11 7 11z"/><circle cx="12" cy="10" r="2.5"/>',
  chart: '<path d="M4 20V10M10 20V4M16 20v-8M22 20H2"/>',
  cash: '<rect x="2.5" y="6" width="19" height="12" rx="2"/><circle cx="12" cy="12" r="2.8"/><path d="M6 9.5v.1M18 14.5v.1"/>',
  folder: '<path d="M3 6.5A1.5 1.5 0 0 1 4.5 5H9l2 2.5h8.5A1.5 1.5 0 0 1 21 9v9.5a1.5 1.5 0 0 1-1.5 1.5h-15A1.5 1.5 0 0 1 3 18.5z"/>',
  video: '<rect x="3" y="6" width="13" height="12" rx="2"/><path d="m16 10.5 5-3v9l-5-3z"/>',
  quiz: '<rect x="4" y="4" width="16" height="16" rx="3"/><path d="m8.5 12.2 2.5 2.5 4.5-5"/>',
  hourglass: '<path d="M6 3h12M6 21h12M7 3c0 5 5 6 5 9s-5 4-5 9M17 3c0 5-5 6-5 9s5 4 5 9"/>',
  bulb: '<path d="M9 18h6M10 21h4M12 3a6 6 0 0 0-3.5 10.9c.6.5 1 1.2 1 2.1h5c0-.9.4-1.6 1-2.1A6 6 0 0 0 12 3z"/>',
  home: '<path d="M3 11 12 3l9 8M5 9.5V20h14V9.5M10 20v-6h4v6"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8v.1"/>',
  zap: '<path d="M13 3 5 13.5h6L10 21l9-11h-6z"/>',
  heart: '<path d="M12 20s-8-4.7-8-10.5A4.5 4.5 0 0 1 12 7a4.5 4.5 0 0 1 8 2.5C20 15.3 12 20 12 20z"/>'
};
const ico = (n, s = 20, cls = '') =>
  `<svg class="i ${cls}" width="${s}" height="${s}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONS[n] || ICONS.layers}</svg>`;

/* icône d'une catégorie : clé d'icône enregistrée, sinon déduite du nom */
const CAT_BY_NAME = [[/inform|num[eé]r/i, 'laptop'], [/menuis|bois/i, 'square'], [/coutur|mode/i, 'scissors'], [/cuisin|restaur/i, 'utensils'],
  [/agri|[eé]levage/i, 'sprout'], [/entrepr|gestion/i, 'trend'], [/[eé]lectr|m[eé]can/i, 'wrench'], [/coiff|beaut/i, 'sparkle'],
  [/cordonn|maroq/i, 'shoe'], [/langue|commun/i, 'chat'], [/market/i, 'megaphone'], [/art|artisan/i, 'palette']];
function catIcon(c) {
  if (c && ICONS[c.icon]) return c.icon;
  const n = (c && (c.category_name || c.name)) || '';
  for (const [re, k] of CAT_BY_NAME) if (re.test(n)) return k;
  return 'layers';
}

/* ------------------------------------------------------------------ motifs (inspirés des murs peints de Tiébélé et du Faso Dan Fani) */
const PAL = [
  { bg: '#0F6B4D', a: '#F4B22B', b: '#0A2A20' },   // forêt
  { bg: '#F4B22B', a: '#0A2A20', b: '#C8472B' },   // soleil
  { bg: '#C8472B', a: '#FFE2B0', b: '#4E1608' },   // latérite
  { bg: '#1D2E66', a: '#E8EDFF', b: '#F4B22B' },   // indigo
  { bg: '#16201C', a: '#F4B22B', b: '#F3EFE4' },   // charbon
  { bg: '#CDE6DA', a: '#0F6B4D', b: '#0A2A20' },   // menthe
  { bg: '#D98E2B', a: '#FFF0CF', b: '#6E3508' },   // ocre
  { bg: '#F0F2EC', a: '#0A2A20', b: '#C8472B' }    // coton
];
const PATTERNS = {
  chevron: (a, b) => `<path d="M0 22 16 6l16 16 16-16 16 16" fill="none" stroke="${a}" stroke-width="6"/><path d="M0 46 16 30l16 16 16-16 16 16" fill="none" stroke="${b}" stroke-width="3"/>`,
  diamond: (a, b) => `<path d="M32 6 58 32 32 58 6 32z" fill="none" stroke="${a}" stroke-width="5"/><path d="M32 22 42 32 32 42 22 32z" fill="${b}"/>`,
  stripes: (a, b) => `<rect x="0" y="0" width="9" height="64" fill="${a}"/><rect x="14" y="0" width="3" height="64" fill="${b}"/><rect x="22" y="0" width="14" height="64" fill="${a}" opacity=".55"/><rect x="41" y="0" width="3" height="64" fill="${b}"/><rect x="49" y="0" width="9" height="64" fill="${a}"/><path d="M0 32h64" stroke="${b}" stroke-width="2" stroke-dasharray="4 6"/>`,
  triangle: (a, b) => `<path d="M0 64 32 14l32 50z" fill="${a}"/><path d="M32 40 44 64H20z" fill="${b}"/>`,
  check: (a, b) => `<rect width="32" height="32" fill="${a}"/><rect x="32" y="32" width="32" height="32" fill="${a}"/><rect x="40" y="8" width="16" height="16" fill="${b}"/><rect x="8" y="40" width="16" height="16" fill="${b}"/>`,
  cross: (a, b) => `<path d="M32 12v40M12 32h40" stroke="${a}" stroke-width="7"/><circle cx="6" cy="6" r="4" fill="${b}"/><circle cx="58" cy="58" r="4" fill="${b}"/><circle cx="58" cy="6" r="4" fill="${b}"/><circle cx="6" cy="58" r="4" fill="${b}"/>`,
  wave: (a, b) => `<path d="M0 18c8-12 24-12 32 0s24 12 32 0" fill="none" stroke="${a}" stroke-width="6"/><path d="M0 46c8-12 24-12 32 0s24 12 32 0" fill="none" stroke="${b}" stroke-width="3"/>`,
  dots: (a, b) => `<circle cx="16" cy="16" r="9" fill="${a}"/><circle cx="16" cy="16" r="3.5" fill="${b}"/><circle cx="48" cy="48" r="9" fill="${a}"/><circle cx="48" cy="48" r="3.5" fill="${b}"/>`
};
const PAT_KEYS = Object.keys(PATTERNS);
const PAT_BY_ICON = { laptop: 'check', square: 'chevron', scissors: 'stripes', utensils: 'diamond', sprout: 'triangle', trend: 'cross', wrench: 'wave', sparkle: 'dots', shoe: 'chevron', chat: 'wave', megaphone: 'cross', palette: 'diamond', layers: 'diamond' };
const _patCache = {};
function patternURL(kind, pal, size = 64) {
  const key = kind + pal + size;
  if (_patCache[key]) return _patCache[key];
  const p = PAL[pal % PAL.length];
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="${size}" height="${size}" viewBox="0 0 64 64"><rect width="64" height="64" fill="${p.bg}"/>${PATTERNS[kind](p.a, p.b)}</svg>`;
  return (_patCache[key] = `url('data:image/svg+xml,${encodeURIComponent(svg).replace(/'/g, '%27')}')`);
}
const patFor = c => PAT_BY_ICON[catIcon(c)] || PAT_KEYS[(c.category_id || c.id || 0) % PAT_KEYS.length];
/* fond pattern en CSS (style inline) */
const patBG = (kind, pal, size = 64) => `background-color:${PAL[pal % 8].bg};background-image:${patternURL(kind, pal, size)};background-size:${size}px ${size}px`;

/* ------------------------------------------------------------------ mouvement */
const FX = { reduced: matchMedia('(prefers-reduced-motion: reduce)').matches, par: [], io: null, cio: null, raf: 0 };
const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
const maxScroll = () => Math.max(0, document.documentElement.scrollHeight - innerHeight);

/* défilement fluide (inertie) : souris et pavé tactile d'ordinateur, jamais sur mobile */
const SS = { target: 0, cur: 0, raf: 0 };
function smoothTo(y) {
  y = clamp(y, 0, maxScroll());
  if (FX.reduced || !SS.on) { scrollTo(0, y); return; }
  SS.target = y; if (!SS.raf) SS.raf = requestAnimationFrame(ssTick);
}
function ssTick() {
  SS.cur += (SS.target - SS.cur) * 0.12;
  if (Math.abs(SS.target - SS.cur) < 0.5) { SS.cur = SS.target; scrollTo(0, SS.cur); SS.raf = 0; return; }
  scrollTo(0, SS.cur); SS.raf = requestAnimationFrame(ssTick);
}
function initSmooth() {
  if (FX.reduced || matchMedia('(pointer: coarse)').matches) return;
  SS.on = true; SS.cur = SS.target = scrollY;
  addEventListener('wheel', e => {
    if (e.ctrlKey || e.defaultPrevented || e.deltaX && Math.abs(e.deltaX) > Math.abs(e.deltaY)) return;
    for (let el = e.target; el && el !== document.body; el = el.parentElement) {
      const o = getComputedStyle(el).overflowY;
      if ((o === 'auto' || o === 'scroll') && el.scrollHeight > el.clientHeight + 1) return;
    }
    e.preventDefault();
    if (!SS.raf) SS.cur = SS.target = scrollY;
    SS.target = clamp(SS.target + e.deltaY * (e.deltaMode === 1 ? 34 : 1), 0, maxScroll());
    if (!SS.raf) SS.raf = requestAnimationFrame(ssTick);
  }, { passive: false });
  addEventListener('scroll', () => { if (!SS.raf) SS.cur = SS.target = scrollY; }, { passive: true });
}
function scrollTop0() { SS.target = SS.cur = 0; scrollTo(0, 0); }

/* boucle de scroll : barre de progression, parallaxe, entête */
const scrollSubs = [];
function onScrollFrame(fn) { scrollSubs.push(fn); }
function fxLoop() {
  FX.raf = 0;
  const y = scrollY, vh = innerHeight;
  const bar = document.getElementById('sbar');
  if (bar) bar.style.transform = `scaleX(${maxScroll() ? y / maxScroll() : 0})`;
  const nav = document.querySelector('.nav');
  if (nav) nav.classList.toggle('solid', y > 24);
  for (const p of FX.par) {
    if (!p.el.isConnected) continue;
    const r = p.el.getBoundingClientRect();
    if (r.bottom < -200 || r.top > vh + 200) continue;
    p.el.style.setProperty('--py', ((r.top + r.height / 2 - vh / 2) * -p.k).toFixed(1) + 'px');
  }
  for (const fn of scrollSubs) fn(y, vh);
}
function requestFx() { if (!FX.raf) FX.raf = requestAnimationFrame(fxLoop); }
addEventListener('scroll', requestFx, { passive: true });
addEventListener('resize', requestFx);

/* à appeler après chaque rendu de page */
function fxInit(root = document, partial = false) {
  const par = [...root.querySelectorAll('[data-par]')].map(el => ({ el, k: +el.dataset.par }));
  if (partial) FX.par = FX.par.concat(par); else { scrollSubs.length = 0; FX.par = par; }
  if (FX.reduced) { root.querySelectorAll('[data-r],[data-count]').forEach(e => { e.classList.add('in'); if (e.dataset.count) e.textContent = fmtCount(e.dataset.count, e); }); }
  else {
    if (!FX.io) FX.io = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { e.target.classList.add('in'); FX.io.unobserve(e.target); } }), { threshold: .12, rootMargin: '0px 0px -6% 0px' });
    root.querySelectorAll('[data-r]').forEach(e => { e.style.setProperty('--d', (e.dataset.rd || 0) + 'ms'); FX.io.observe(e); });
    if (!FX.cio) FX.cio = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { countUp(e.target); FX.cio.unobserve(e.target); } }), { threshold: .5 });
    root.querySelectorAll('[data-count]').forEach(e => { e.textContent = fmtCount(0, e); FX.cio.observe(e); });
  }
  root.querySelectorAll('[data-spot]').forEach(el => el.addEventListener('pointermove', e => {
    const r = el.getBoundingClientRect(); el.style.setProperty('--mx', (e.clientX - r.left) + 'px'); el.style.setProperty('--my', (e.clientY - r.top) + 'px');
  }));
  root.querySelectorAll('[data-tilt]').forEach(el => {
    const k = +el.dataset.tilt || 10;
    el.addEventListener('pointermove', e => { if (e.pointerType !== 'mouse' || FX.reduced) return; const r = el.getBoundingClientRect(); const x = (e.clientX - r.left) / r.width - .5, y = (e.clientY - r.top) / r.height - .5; el.style.setProperty('--rx', (-y * k).toFixed(2) + 'deg'); el.style.setProperty('--ry', (x * k).toFixed(2) + 'deg'); });
    el.addEventListener('pointerleave', () => { el.style.setProperty('--rx', '0deg'); el.style.setProperty('--ry', '0deg'); });
  });
  requestFx();
}
const fmtCount = (v, el) => new Intl.NumberFormat('fr-FR').format(Math.round(+v)).replace(/[  ]/g, ' ') + (el && el.dataset.suffix ? el.dataset.suffix : '');
function countUp(el) {
  const to = +el.dataset.count, t0 = performance.now(), D = 1500;
  (function step(t) { const p = clamp((t - t0) / D, 0, 1), e = 1 - Math.pow(1 - p, 4); el.textContent = fmtCount(to * e, el); if (p < 1) requestAnimationFrame(step); })(t0);
}

/* découpe un titre en mots pour l'animation d'ouverture */
const splitWords = t => t.split(' ').map((w, i) => `<span class="w"><span style="--i:${i}">${w}</span></span>`).join(' ');
