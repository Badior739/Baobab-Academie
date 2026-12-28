'use strict';
/* Savoir Faso Académie — noyau : outils, navigation, pages publiques */
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const safeUrl = u => { const s = String(u || '').trim(); return (s.startsWith('/') && !s.startsWith('//')) || /^https?:\/\//i.test(s) ? s : ''; };
const STATIC_CATEGORIES = [
  { id: 1, name: 'Informatique & Numérique', icon: 'laptop', courses: 0 },
  { id: 2, name: 'Menuiserie & Bois', icon: 'square', courses: 0 },
  { id: 3, name: 'Couture & Mode', icon: 'scissors', courses: 0 },
  { id: 4, name: 'Cuisine & Restauration', icon: 'utensils', courses: 0 },
  { id: 5, name: 'Agriculture & Élevage', icon: 'sprout', courses: 0 },
  { id: 6, name: 'Entrepreneuriat & Gestion', icon: 'trend', courses: 0 },
  { id: 7, name: 'Électricité & Mécanique', icon: 'wrench', courses: 0 },
  { id: 8, name: 'Coiffure & Beauté', icon: 'sparkle', courses: 0 },
  { id: 9, name: 'Cordonnerie & Maroquinerie', icon: 'shoe', courses: 0 },
  { id: 10, name: 'Langues & Communication', icon: 'chat', courses: 0 },
  { id: 11, name: 'Marketing digital', icon: 'megaphone', courses: 0 },
  { id: 12, name: 'Art & Artisanat', icon: 'palette', courses: 0 }
];
const STATIC_CONFIG = {
  settings: { platform_name: 'Savoir Faso Académie', commission_pct: '20', mode_test: '0', contact_email: '', contact_phone: '' },
  categories: STATIC_CATEGORIES
};
const S = { user: null, cfg: null, dataStatus: 'loading' };
const ROUTES = [];
const on = (re, fn) => ROUTES.push([re, fn]);

async function api(path, opt = {}) {
  const o = { method: opt.method || 'GET', headers: { 'X-Requested-With': 'baobab' }, credentials: 'same-origin' };
  if (opt.body !== undefined) { o.headers['Content-Type'] = 'application/json'; o.body = JSON.stringify(opt.body); }
  let r;
  try { r = await fetch('/api' + path, o); } catch (e) { throw new Error('Connexion impossible. Vérifiez votre accès Internet.'); }
  let d = {};
  try { d = await r.json(); } catch (e) { /* vide */ }
  if (!r.ok) { const e = new Error(d.error || 'Une erreur est survenue'); e.status = r.status; e.isApi = true; throw e; }
  return d;
}

/* ---------- formats ---------- */
const nf = new Intl.NumberFormat('fr-FR');
const num = n => nf.format(n || 0).replace(/[  ]/g, ' ');
const fcfa = n => n > 0 ? num(n) + ' FCFA' : 'Gratuit';
const LEVELS = { debutant: 'Débutant', intermediaire: 'Intermédiaire', avance: 'Avancé', tous: 'Tous niveaux' };
const dur = m => { m = +m || 0; if (m < 60) return m + ' min'; const h = Math.floor(m / 60), r = m % 60; return h + ' h' + (r ? ' ' + String(r).padStart(2, '0') : ''); };
const fdate = s => s ? new Date(s.replace(' ', 'T') + 'Z').toLocaleDateString('fr-FR', { day: 'numeric', month: 'long', year: 'numeric' }) : '';
const plural = (n, a, b) => `${n} ${n > 1 ? b : a}`;
const stars = (r, n) => {
  const v = Math.round(+r || 0);
  return `<span class="stars">${r ? `<b>${(+r).toFixed(1)}</b>` : ''}${[1, 2, 3, 4, 5].map(i => ico('star', 15, i <= v ? '' : 'off')).join('')}${n != null ? `<span class="n">(${n})</span>` : ''}</span>`;
};
const ST = { brouillon: ['Brouillon', 'grey'], en_attente: ['En attente', 'gold'], publie: ['Publiée', ''], refuse: ['Refusée', 'red'], valide: ['Validé', ''], actif: ['Actif', ''], suspendu: ['Suspendu', 'red'] };
const badge = s => { const [t, c] = ST[s] || [s, 'grey']; return `<span class="badge ${c}">${t}</span>`; };
const METHODS = { orange: 'Orange Money', moov: 'Moov Money', wave: 'Wave', test: 'Paiement test', gratuit: 'Gratuit' };
const shortCat = n => String(n).split(/\s*&\s*/)[0];

function md(t) {
  const inl = s => s.replace(/\*\*(.+?)\*\*/g, '<b>$1</b>').replace(/\*(.+?)\*/g, '<i>$1</i>')
    .replace(/(https?:\/\/[^\s<]+)/g, '<a href="$1" target="_blank" rel="noopener">$1</a>');
  let out = '', list = null;
  const close = () => { if (list) { out += `</${list}>`; list = null; } };
  for (const l of esc(t).split('\n')) {
    let m;
    if ((m = l.match(/^## (.*)/))) { close(); out += '<h2>' + inl(m[1]) + '</h2>'; }
    else if ((m = l.match(/^[-•] (.*)/))) { if (list !== 'ul') { close(); out += '<ul>'; list = 'ul'; } out += '<li>' + inl(m[1]) + '</li>'; }
    else if ((m = l.match(/^\d+\. (.*)/))) { if (list !== 'ol') { close(); out += '<ol>'; list = 'ol'; } out += '<li>' + inl(m[1]) + '</li>'; }
    else if (!l.trim()) close();
    else { close(); out += '<p>' + inl(l) + '</p>'; }
  }
  close(); return out;
}

function videoEmbed(url) {
  if (!url) return '<div class="empty"><p>Aucune vidéo pour cette leçon.</p></div>';
  let m;
  if ((m = url.match(/(?:youtube\.com\/watch\?v=|youtu\.be\/|youtube\.com\/embed\/)([\w-]{11})/)))
    return `<div class="video video-shield" oncontextmenu="return false"><iframe src="https://www.youtube-nocookie.com/embed/${m[1]}?controls=1&amp;rel=0&amp;modestbranding=1&amp;iv_load_policy=3&amp;playsinline=1&amp;fs=0&amp;disablekb=1" allow="accelerometer; encrypted-media; picture-in-picture" referrerpolicy="strict-origin-when-cross-origin"></iframe><div class="yt-block-top" aria-hidden="true"></div><div class="yt-block-bl" aria-hidden="true"></div><div class="yt-block-br" aria-hidden="true"></div></div>`;
  if ((m = url.match(/vimeo\.com\/(\d+)/)))
    return `<div class="video"><iframe src="https://player.vimeo.com/video/${m[1]}" allowfullscreen></iframe></div>`;
  if (url.startsWith('/media/') || /\.(mp4|webm|mov|m4v)(\?.*)?$/i.test(url)) {
    const vsu = url.startsWith('/media/') ? url : safeUrl(url);
    if (!vsu) return '<div class="empty"><p>Lien vidéo invalide.</p></div>';
    return `<div class="video" oncontextmenu="return false"><video controls controlsList="nodownload" disablePictureInPicture preload="metadata" src="${esc(vsu)}"></video></div>`;
  }
  const su = safeUrl(url);
  if (!su) return '<div class="empty"><p>Lien vidéo invalide.</p></div>';
  return `<div class="card pad"><p>Cette vidéo est hébergée sur un autre site.</p><a class="btn" href="${esc(su)}" target="_blank" rel="noopener noreferrer">Ouvrir la vidéo ${ico('arrow-ur', 16)}</a></div>`;
}

const LOGO = `<svg viewBox="0 0 48 48" aria-hidden="true"><rect width="48" height="48" rx="13" fill="#0A2A20"/><path d="M19.5 37c1.5-3.4 2.1-7.2 1.7-11.6h5.6c-.4 4.4.2 8.2 1.7 11.6z" fill="#F4B22B"/><path d="M24 27v-7M24 25l-8-7M24 25l8-7M24 22l-3.5-9M24 22l3.5-9" stroke="#F4B22B" stroke-width="2.3" stroke-linecap="round" fill="none"/><circle cx="14.5" cy="15.5" r="4.2" fill="#F4B22B"/><circle cx="21" cy="11" r="4.4" fill="#F4B22B"/><circle cx="27.5" cy="11" r="4.4" fill="#F4B22B"/><circle cx="34" cy="15.5" r="4.2" fill="#F4B22B"/><path d="M7 41.5l3-3 3 3 3-3 3 3 3-3 3 3 3-3 3 3 3-3 3 3 3-3 3 3" stroke="#C8472B" stroke-width="2.2" fill="none" stroke-linejoin="round"/></svg>`;

/* couverture générée : motif selon le domaine, couleurs selon le choix du formateur */
function coverHTML(c, o = {}) {
  const lv = o.level === false ? '' : `<span class="lv">${LEVELS[c.level] || ''}</span>`;
  const chip = `<span class="ci">${ico(catIcon(c), 22)}</span>`;
  const cu = safeUrl(c.cover_url);
  if (cu) return `<span class="cover img" style="background-image:url('${esc(cu)}')">${chip}${lv}</span>`;
  return `<span class="cover" style="${patBG(patFor(c), c.cover_color || 0)}">${chip}${lv}</span>`;
}

function isNewCourse(c) {
  const days = parseInt((S.cfg && S.cfg.settings && S.cfg.settings.new_badge_days) ?? '14', 10);
  if (!days || days <= 0 || !c.created_at) return false;
  const ts = Date.parse(String(c.created_at).replace(' ', 'T') + (String(c.created_at).endsWith('Z') ? '' : 'Z'));
  if (!Number.isFinite(ts)) return false;
  return (Date.now() - ts) <= days * 86400000;
}

const courseCard = (c, i = 0) => `
<a class="cc" href="#/cours/${c.id}" data-r data-rd="${Math.min(i, 5) * 70}">
  ${coverHTML(c)}
  <span class="cc-body">
    <span class="cc-cat">${esc(shortCat(c.category_name || ''))}${isNewCourse(c) ? ' <span class="badge-new">Nouveau</span>' : ''}</span>
    <span class="cc-title">${esc(c.title)}</span>
    <span class="cc-meta"><span>${ico('user', 14)}${esc(c.instructor_name)}</span></span>
    <span class="cc-meta"><span>${ico('book', 14)}${plural(c.lessons_count, 'leçon', 'leçons')}</span><span>${ico('clock', 14)}${dur(c.duration)}</span><span>${ico('users', 14)}${num(c.students)}</span></span>
    <span class="cc-foot"><span>${c.rating ? stars(c.rating, c.rating_count) : (isNewCourse(c) ? '<span class="small muted">Nouveau</span>' : '<span class="small muted">Aucun avis</span>')}</span><span class="price ${c.price ? '' : 'free'}">${fcfa(c.price)}</span></span>
  </span>
</a>`;

/* ---------- interface : toasts, fenêtres ---------- */
function toast(msg, type = '') {
  $$('.toast').forEach(t => t.remove());
  const t = document.createElement('div'); t.className = 'toast ' + type;
  t.innerHTML = (type === 'err' ? ico('info', 18) : type === 'ok' ? ico('check', 18) : '') + `<span>${esc(msg)}</span>`;
  document.body.appendChild(t); setTimeout(() => t.remove(), 3800);
}
function modal(html, opts = {}) {
  closeModal();
  const bg = document.createElement('div'); bg.className = 'modal-bg'; bg.id = 'modal';
  bg.innerHTML = `<div class="modal" style="${opts.wide ? 'max-width:880px' : ''}">${html}</div>`;
  bg.addEventListener('mousedown', e => { if (e.target === bg && !opts.sticky) closeModal(); });
  document.body.appendChild(bg); return bg;
}
function closeModal() { const m = $('#modal'); if (m) m.remove(); }
addEventListener('keydown', e => { if (e.key === 'Escape') closeModal(); });

/* affiche une page : view(html, { dark: true, page: 'dash' }) */
let _paintedRouteId = -1;
function view(html, o = {}) {
  _paintedRouteId = _routeId;
  document.body.dataset.hero = o.dark ? 'dark' : '';
  document.body.dataset.page = o.page || '';
  const app = $('#app');
  app.innerHTML = `<div class="page-in">${html}</div>`;
  scrollTop0();
  fxInit(app);
  if (o.dark) requestAnimationFrame(() => requestAnimationFrame(() => $('.hero,.banner,.cp', app)?.classList.add('go')));
  renderNavActive();
}
const go = h => { if (location.hash === h) route(); else location.hash = h; };
const err = (el, msg) => { el.innerHTML = msg ? `<div class="err">${ico('info', 18)}<span>${esc(msg)}</span></div>` : ''; };
async function busy(btn, fn) {
  const t = btn.innerHTML, w = btn.offsetWidth;
  btn.disabled = true; btn.style.minWidth = w + 'px'; btn.innerHTML = '<span class="spin" style="width:16px;height:16px;border-width:2px;border-color:rgba(127,127,127,.4);border-top-color:currentColor"></span>';
  try { return await fn(); } finally { btn.disabled = false; btn.innerHTML = t; btn.style.minWidth = ''; }
}
const emptyBox = (icon, title, text, action = '') => `<div class="empty"><div class="ill">${ico(icon, 38)}</div><h3>${title}</h3><p>${text}</p>${action}</div>`;

/* ---------- navigation ---------- */
const homeFor = u => !u ? '#/connexion' : u.role === 'admin' ? '#/admin' : u.role === 'formateur' ? '#/formateur' : '#/mes-formations';
function renderNav() {
  const u = S.user, name = S.cfg?.settings.platform_name || 'Savoir Faso Académie';
  const initials = u ? u.name.split(/\s+/).map(w => w[0]).slice(0, 2).join('').toUpperCase() : '';
  const av = u ? (u.avatar ? `<span class="avatar"><img src="${esc(u.avatar)}" alt=""></span>` : `<span class="avatar">${esc(initials)}</span>`) : '';
  $('#nav').innerHTML = `
  <div id="sbar"></div>
  <header class="nav"><div class="wrap">
    <a class="brand" href="#/" aria-label="Accueil">${LOGO}<span>${esc(name.split(' ')[0])}<small>${esc(name.split(' ').slice(1).join(' ') || 'Académie')}</small></span></a>
    <form class="nav-search" id="navsearch" role="search">${ico('search', 16)}<input type="search" placeholder="Rechercher un cours…" aria-label="Rechercher une formation"></form>
    <span class="grow"></span>
    <button class="burger" id="burger" aria-label="Ouvrir le menu">${ico('menu', 26)}</button>
    <nav class="nav-links" id="navlinks">
      <a class="l" href="#/catalogue" data-k="catalogue">Formations</a>
      ${!u || u.role === 'apprenant' ? '<a class="l" href="#/enseigner" data-k="enseigner">Devenir formateur</a>' : ''}
      ${u && u.role === 'apprenant' ? '<a class="l" href="#/mes-formations" data-k="mes-formations">Mes formations</a>' : ''}
      ${u && u.role === 'formateur' ? '<a class="l" href="#/formateur" data-k="formateur">Espace formateur</a>' : ''}
      ${u && u.role === 'admin' ? '<a class="l" href="#/admin" data-k="admin">Administration</a>' : ''}
      ${u ? `<div class="menu" id="umenu"><button class="ubtn" id="ubtn" aria-haspopup="true">${av}<span>${esc(u.name.split(' ')[0])}</span>${ico('down', 16)}</button>
        <div class="menu-pop">
          <div class="who"><b>${esc(u.name)}</b><div class="small muted">${esc(u.email)}</div></div>
          <a href="${homeFor(u)}">${ico(u.role === 'admin' ? 'gear' : u.role === 'formateur' ? 'dash' : 'book', 18)}${u.role === 'admin' ? 'Administration' : u.role === 'formateur' ? 'Espace formateur' : 'Mes formations'}</a>
          <a href="#/profil">${ico('user', 18)}Mon profil</a>
          <button id="logout">${ico('logout', 18)}Se déconnecter</button>
        </div></div>`
      : `<a class="l" href="#/connexion" data-k="connexion">Se connecter</a><a class="btn gold sm" href="#/inscription">Créer un compte</a>`}
    </nav>
  </div></header>`;
  $('#navsearch').onsubmit = e => { e.preventDefault(); const v = $('input', e.target).value.trim(); go('#/catalogue' + (v ? '?q=' + encodeURIComponent(v) : '')); };
  $('#burger').onclick = () => $('#navlinks').classList.toggle('open');
  const ub = $('#ubtn'); if (ub) ub.onclick = e => { e.stopPropagation(); $('#umenu').classList.toggle('open'); };
  const lo = $('#logout'); if (lo) lo.onclick = async () => { await api('/auth/logout', { method: 'POST', body: {} }); S.user = null; renderNav(); go('#/'); toast('À bientôt !'); };
  renderNavActive(); requestFx();
}
function renderNavActive() {
  const p = parseHash().path.split('/')[1] || '';
  $$('#navlinks a.l').forEach(a => a.classList.toggle('on', a.dataset.k === p));
}
document.addEventListener('click', e => {
  const m = $('#umenu'); if (m && !m.contains(e.target)) m.classList.remove('open');
  if (e.target.closest('#navlinks a')) $('#navlinks')?.classList.remove('open');
  const a = e.target.closest('a[data-scroll]');
  if (a) { e.preventDefault(); const t = $(a.getAttribute('data-scroll')); if (t) smoothTo(t.getBoundingClientRect().top + scrollY - 120); }
});

const weaveHTML = (pal = 0, kind = 'chevron') => `<div class="weave" aria-hidden="true"><i style="background-image:${patternURL(kind, pal, 64)};background-size:64px 64px"></i></div>`;
function renderFoot() {
  const s = S.cfg.settings;
  $('#foot').innerHTML = `<footer>${weaveHTML(1, 'diamond')}<div class="wrap"><div class="fgrid">
    <div><a class="brand" href="#/">${LOGO}<span>${esc(s.platform_name.split(' ')[0])}<small>${esc(s.platform_name.split(' ').slice(1).join(' '))}</small></span></a>
      <p class="mt" style="max-width:330px">La plateforme burkinabè de formation en ligne : apprenez un métier avec des professionnels, à votre rythme.</p><p class="small" style="margin-top:10px;opacity:.88">Paiements : Orange Money · Moov Money · Wave</p></div>
    <div><h4>Apprendre</h4><a href="#/catalogue">Toutes les formations</a><a href="#/mes-formations">Mes formations</a><a href="#/verifier">Vérifier un certificat</a></div>
    <div><h4>Enseigner</h4><a href="#/enseigner">Devenir formateur</a><a href="#/inscription?role=formateur">Créer un compte formateur</a></div>
    <div><h4>Contact & Légal</h4>${s.contact_email ? `<div class="sc-i">${ico('mail', 17)}<a class="f-mail" href="mailto:${esc(s.contact_email)}">${esc(s.contact_email)}</a></div>` : ''}${s.contact_phone ? `<div class="sc-i">${ico('phone', 17)}<span>${esc(s.contact_phone)}</span></div>` : ''}<div class="sc-i">${ico('pin', 17)}<span>Bobo-Dioulasso, Secteur 2, Burkina Faso</span></div><div class="mt legal-links"><a href="#/confidentialite">Confidentialité</a><span aria-hidden="true">·</span><a href="#/cgu">CGU</a></div></div>
  </div><div class="fl"><span>© ${new Date().getFullYear()} ${esc(s.platform_name)}</span><span>Fait au Faso pour ceux qui apprennent en travaillant.</span></div></div></footer>`;
}

/* ---------- routeur ---------- */
function parseHash() {
  const h = location.hash.slice(1) || '/';
  const [p, qs] = h.split('?');
  return { path: p || '/', query: Object.fromEntries(new URLSearchParams(qs || '')) };
}
let _routeId = 0;
async function route() {
  closeModal();
  const { path, query } = parseHash();
  trackPageView(path);
  $('#navlinks')?.classList.remove('open');
  const existingBar = $('#maint-admin-bar');
  if (existingBar) existingBar.remove();
  if (S.cfg?.settings?.maintenance_mode === '1' && path !== '/mgs-gate') {
    const forcePreview = sessionStorage.getItem('sfa_maint_preview') === '1';
    if (S.user?.role !== 'admin' || forcePreview) {
      document.body.dataset.hero = '';
      document.body.dataset.page = 'auth';
      const msg = S.cfg?.settings?.maintenance_message || 'Nous effectuons une courte maintenance pour améliorer votre expérience. Nous revenons très vite !';
      const exitBtn = S.user?.role === 'admin' ? `<button class="btn ghost sm mt" id="maint-exit-preview">Quitter l'aperçu visiteur</button>` : '';
      view(`<div class="maint-wrap"><div class="maint-card">${LOGO}<h1>Maintenance en cours</h1><p class="muted">${esc(msg)}</p><div class="maint-bar"><i></i><i></i><i></i></div>${exitBtn}</div></div>`, { page: 'auth', dark: true });
      const eb = $('#maint-exit-preview');
      if (eb) eb.onclick = () => { sessionStorage.removeItem('sfa_maint_preview'); route(); };
      return;
    } else {
      const bar = document.createElement('div');
      bar.id = 'maint-admin-bar';
      bar.className = 'maint-admin-bar';
      bar.innerHTML = `<span><b>Mode maintenance actif</b> — seul l'administrateur voit le site.</span><button type="button" id="maint-go-preview">Aperçu visiteur</button>`;
      document.body.prepend(bar);
      $('#maint-go-preview').onclick = () => { sessionStorage.setItem('sfa_maint_preview', '1'); route(); };
    }
  }
  const id = ++_routeId;
  for (const [re, fn] of ROUTES) {
    const m = path.match(re);
    if (!m) continue;
    const t = setTimeout(() => { if (id === _routeId && _paintedRouteId !== id) { document.body.dataset.hero = ''; document.body.dataset.page = ''; $('#app').innerHTML = '<div class="loading"><div class="sfa-loader" role="status" aria-label="Chargement"><span></span><span></span><span></span></div></div>'; } }, 220);
    try { await fn(m.slice(1), query); }
    catch (e) {
      if (id !== _routeId) return;
      if (e.status === 401) { clearTimeout(t); return go('#/connexion?next=' + encodeURIComponent(path)); }
      console.error('Route error:', path, e);
      const userMsg = e && (e.isApi || typeof e.status === 'number') ? e.message : 'Un problème technique est survenu lors du chargement de cette page. Merci de réessayer.';
      view(`<div class="wrap">${emptyBox('info', 'Cette page n\'est pas disponible', esc(userMsg), '<a class="btn mt" href="#/">Retour à l\'accueil</a>')}</div>`);
    }
    clearTimeout(t); return;
  }
  view(`<div class="wrap">${emptyBox('globe', 'Page introuvable', 'Le lien est peut-être incorrect.', '<a class="btn mt" href="#/">Retour à l\'accueil</a>')}</div>`);
}
function need(...roles) {
  if (!S.user) { go('#/connexion?next=' + encodeURIComponent(parseHash().path)); return false; }
  if (roles.length && !roles.includes(S.user.role)) { go(homeFor(S.user)); return false; }
  return true;
}
const afterLogin = q => go(q.next ? '#' + q.next : homeFor(S.user));

/* ================================================================ ACCUEIL */
function faqHTML(kind = 'learner') {
  const pct = 100 - (+S.cfg.settings.commission_pct);
  if (kind === 'instructor') {
    const items = [
      ['Combien vais-je gagner sur chaque vente ?', `Vous conservez ${pct} % du prix de vente de chaque inscription validée. Les reversements sont effectués par Mobile Money (Orange Money, Moov Money ou Wave).`],
      ['Comment sont validés les comptes formateurs ?', 'Après votre inscription, notre équipe vérifie votre profil avant l\'ouverture de la publication pour garantir des cours pratiques et sérieux aux apprenants.'],
      ['Quels formats de cours puis-je ajouter ?', 'Vous pouvez structurer votre formation en sections et leçons : vidéos (YouTube, Vimeo ou fichier), fiches texte, documents PDF et quiz final pour délivrer le certificat.'],
      ['Combien coûte la mise en ligne d\'une formation ?', 'La création et l\'hébergement de votre formation sont gratuits. La plateforme prélève uniquement sa commission lors d\'une vente effective.']
    ];
    return `<div class="faq">${items.map(([q, a], i) => `<div class="fq ${i === 0 ? 'open' : ''}" data-r data-rd="${i * 60}"><button aria-expanded="${i === 0}">${q}${ico('down', 20)}</button><div class="a"><div><p>${a}</p></div></div></div>`).join('')}</div>`;
  }
  const items = [
    ['Comment payer une formation ?', 'Par Orange Money, Moov Money ou Wave. Vous envoyez le montant, saisissez la référence reçue par SMS, et votre accès s\'ouvre dès que le paiement est confirmé. Les formations gratuites s\'ouvrent immédiatement.'],
    ['Puis-je suivre les cours sur mon téléphone ?', 'Oui. Le site est conçu pour le téléphone : les leçons en texte se chargent vite et les vidéos s\'adaptent à votre écran.'],
    ['Combien de temps l\'accès dure-t-il ?', 'Sans limite. Une fois inscrit, vous retrouvez la formation quand vous voulez, et vous reprenez là où vous vous êtes arrêté.'],
    ['Comment obtenir mon certificat ?', 'Terminez toutes les leçons et réussissez le quiz final s\'il y en a un. Le certificat s\'ouvre alors avec un code que n\'importe qui peut vérifier sur le site.'],
    ['Comment devenir formateur ?', `Créez un compte formateur, préparez votre formation et soumettez-la. Après relecture par l'équipe, elle est publiée et vous recevez ${pct} % de chaque vente.`]];
  return `<div class="faq">${items.map(([q, a], i) => `<div class="fq ${i === 0 ? 'open' : ''}" data-r data-rd="${i * 60}"><button aria-expanded="${i === 0}">${q}${ico('down', 20)}</button><div class="a"><div><p>${a}</p></div></div></div>`).join('')}</div>`;
}
const bindFaq = () => $$('.fq button').forEach(b => b.onclick = () => { const f = b.parentElement, o = f.classList.toggle('open'); b.setAttribute('aria-expanded', o); });

function processHTML() {
  const steps = [
    ['Choisissez votre formation', 'Parcourez les domaines, comparez les programmes et regardez les aperçus gratuits avant de vous décider.'],
    ['Inscrivez-vous', 'Gratuitement ou par Mobile Money. Votre accès s\'ouvre dès la confirmation du paiement.'],
    ['Apprenez à votre rythme', 'Vidéos, leçons et documents. Votre progression est enregistrée à chaque leçon terminée.'],
    ['Obtenez votre certificat', 'Réussissez le quiz final et téléchargez un certificat vérifiable en ligne.']];
  const th = (k, p) => `<span class="th" style="${patBG(k, p, 32)}"></span>`;
  const panes = [
    `<div class="mock"><div class="mock-h"><i></i><i></i><i></i></div><div class="mock-b">${[['check', 0], ['chevron', 1], ['diamond', 3]].map(([k, p]) => `<div class="mrow">${th(k, p)}<div style="flex:1"><div class="ln"></div><div class="ln s"></div></div><span class="badge">Voir</span></div>`).join('')}</div></div>`,
    `<div class="mock"><div class="mock-h"><i></i><i></i><i></i></div><div class="mock-b"><b>Choisissez votre moyen de paiement</b><div class="mpay"><div class="on">Orange Money</div><div>Moov Money</div><div>Wave</div></div><div class="ln" style="height:42px;border-radius:12px;background:#f1f4f1"></div><div class="btn gold block">J'ai payé</div></div></div>`,
    `<div class="mock"><div class="mock-h"><i></i><i></i><i></i></div><div class="mock-b"><div class="video" style="border-radius:14px;${patBG('stripes', 0, 48)}"><span style="position:absolute;inset:0;display:flex;align-items:center;justify-content:center"><span class="ci" style="width:64px;height:64px;border-radius:50%;background:#fff;color:var(--forest);display:flex;align-items:center;justify-content:center">${ico('play', 28)}</span></span></div><div class="mprog"><i></i></div><div class="small muted">Progression : 68 %</div></div></div>`,
    `<div class="mock"><div class="mock-b"><div class="mcert">${ico('award', 34)}<b>Certificat de réussite</b><div class="small muted">Code vérifiable en ligne</div><div class="ln" style="width:60%;margin:12px auto 0;height:9px;border-radius:5px;background:#e4eae6"></div></div></div></div>`];
  return `<section class="proc" id="proc"><div class="proc-in">
    <div><h2>Du premier clic au certificat</h2><ol class="proc-list">${steps.map(([t, p], i) => `<li class="${i === 0 ? 'on' : ''}" data-i="${i}"><span class="n">${i + 1}</span><div><h3>${t}</h3><p>${p}</p></div></li>`).join('')}<span class="proc-fill"></span></ol></div>
    <div class="proc-vis">${panes.map((p, i) => `<div class="pane ${i === 0 ? 'on' : ''}">${p}</div>`).join('')}</div></div></section>`;
}
function bindProcess() {
  const sec = $('#proc'); if (!sec) return;
  const lis = $$('.proc-list li', sec), panes = $$('.pane', sec), fill = $('.proc-fill', sec);
  let cur = -1;
  const set = i => { if (i === cur) return; cur = i; lis.forEach((l, k) => { l.classList.toggle('on', k === i); l.classList.toggle('done', k < i); }); panes.forEach((p, k) => p.classList.toggle('on', k === i)); fill.style.height = (i / (lis.length - 1) * (lis[lis.length - 1].offsetTop - lis[0].offsetTop)) + 'px'; };
  onScrollFrame((y, vh) => {
    if (innerWidth <= 1000) return;
    const top = sec.offsetTop, h = sec.offsetHeight - vh;
    const p = clamp((y - top) / h, 0, .999);
    set(Math.floor(p * lis.length));
  });
  lis.forEach((l, i) => l.onclick = () => { if (innerWidth > 1000) { const h = sec.offsetHeight - innerHeight; smoothTo(sec.offsetTop + (i + .5) / lis.length * h); } });
  set(0);
}

on(/^\/$/, async () => {
  let courses = [];
  let home = { stats: { courses: 0, learners: 0, lessons: 0, certificates: 0 }, reviews: [] };
  let cats = S.dataStatus === 'ready' ? S.cfg.categories : STATIC_CATEGORIES;
  if (S.dataStatus === 'ready') {
    try {
      const [courseData, homeData] = await Promise.all([api('/courses?sort=populaires&limit=12'), api('/home')]);
      courses = courseData.courses;
      home = homeData;
    } catch (e) {
      S.dataStatus = 'offline';
      cats = STATIC_CATEGORIES;
    }
  }
  const st = home.stats;
  const pal = [0, 3, 2, 4, 1, 3, 0, 2];
  const heroCards = courses.slice(0, 3);
  while (heroCards.length < 3) { const c = cats[heroCards.length % Math.max(1, cats.length)] || { name: 'Formation', id: 0, icon: 'layers' }; heroCards.push({ id: 0, title: 'Des formations en ' + shortCat(c.name).toLowerCase(), category_name: c.name, category_id: c.id, icon: c.icon, price: 0, level: 'tous', cover_color: heroCards.length * 2, lessons_count: 0, duration: 0 }); }
  const sc = (c, k) => `<a class="sc sc${k}" ${c.id ? `href="#/cours/${c.id}"` : 'href="#/catalogue"'} tabindex="-1" data-par="${[.05, .08, .04][k - 1]}">${coverHTML(c)}<div class="b"><div class="t">${esc(c.title)}</div><div class="m"><span>${esc(shortCat(c.category_name || ''))}</span><b>${fcfa(c.price)}</b></div></div></a>`;
  const marq = cats.map(c => `<span>${esc(shortCat(c.name))}</span>`).join('');
  const withCourses = cats.filter(c => c.courses > 0);
  const tiles = cats.slice(0, 8).map((c, i) => `<a class="tile ${i === 0 || i === 5 ? 'w2' : ''}" href="#/catalogue?category=${c.id}" data-r data-rd="${i * 50}"><i class="tp" style="${patBG(PAT_BY_ICON[catIcon(c)] || 'diamond', pal[i % 8], 64)}"></i><span class="ic">${ico(catIcon(c), 24)}</span><span class="go">${ico('arrow-ur', 16)}</span><b>${esc(c.name)}</b><span class="cnt">${plural(c.courses, 'formation', 'formations')}</span></a>`).join('');
  view(`
  ${S.dataStatus !== 'ready' ? `<div class="boot-status" role="status">${S.dataStatus === 'loading' ? 'Chargement des données…' : 'Base temporairement indisponible.'}</div>` : ''}
  <section class="hero" id="hero"><div class="wrap">
    <div>
      <h1>${splitWords('Apprenez un vrai métier, depuis votre téléphone.')}</h1>
      <p class="lead fade d1">Menuiserie, couture, cuisine, informatique, agriculture… Des formations pratiques données par des professionnels burkinabè, avec un certificat à la fin.</p>
      <form class="hsearch fade d2" id="hs" role="search">${ico('search', 20)}<input type="search" placeholder="Quel métier ?" aria-label="Rechercher"><button class="btn gold">Rechercher</button></form>
      <div class="hchips fade d2">${cats.slice(0, 5).map(c => `<a href="#/catalogue?category=${c.id}">${ico(catIcon(c), 15)}${esc(shortCat(c.name))}</a>`).join('')}</div>
      <div class="hproof fade d3"><span>${ico('card', 18)}Paiement Mobile Money</span><span>${ico('shield', 18)}Certificat vérifiable</span><span>${ico('phone', 18)}Fait pour le téléphone</span></div>
    </div>
    <div class="stack" id="stack" data-tilt="8"><div class="stack-in">${sc(heroCards[0], 1)}${sc(heroCards[1], 2)}${sc(heroCards[2], 3)}
      <div class="fchip a"><span class="ic">${ico('award', 20)}</span><span>Certificat obtenu<small>Vérifiable en ligne</small></span></div>
      <div class="fchip b"><span class="ring"><span>72%</span></span><span>Votre progression<small>Reprenez où vous étiez</small></span></div></div></div>
  </div>${weaveHTML(0, 'chevron').replace('class="weave"', 'class="weave" style="margin-top:0"')}</section>
  <div class="marq" aria-hidden="true"><div class="marq-t">${marq}${marq}${marq}${marq}</div></div>

  <section class="sec"><div class="wrap why">
    <div class="why-l" data-r><h2>Des formations qui servent dès le lendemain</h2><p>Pas de théorie qui ne mène nulle part. Chaque cours part du terrain, de l'atelier, de la cuisine ou de la boutique, et vous laisse un savoir-faire que vous pouvez utiliser tout de suite.</p><a class="btn dark mt" href="#/catalogue">Explorer les formations</a></div>
    <div class="why-rows">
      ${[['hammer', 'Des gestes avant la théorie', 'Chaque formation est construite par un praticien : des exemples réels, des étapes claires, des erreurs à éviter.'], ['phone', 'Pensé pour le téléphone', 'Des leçons légères qui se chargent vite, même avec une connexion modeste. Reprenez là où vous en étiez.'], ['card', 'Payez par Mobile Money', 'Orange Money, Moov Money ou Wave. Aucune carte bancaire nécessaire.'], ['award', 'Un certificat qui se vérifie', 'Chaque certificat porte un code que n\'importe quel employeur ou client peut contrôler en ligne.']].map(([ic, t, p], i) => `<div class="why-row" data-spot data-r data-rd="${i * 80}"><span class="ic">${ico(ic === 'hammer' ? 'square' : ic, 26)}</span><div><h3>${t}</h3><p>${p}</p></div></div>`).join('')}
    </div></div></section>

  <section class="sec" style="padding-top:0"><div class="wrap">
    <div class="sec-head"><div><h2>Choisissez votre domaine</h2><p>Du bois au numérique, de la couture à la gestion : un métier à apprendre pour chaque envie.</p></div><a class="tlink" href="#/catalogue">Tout voir ${ico('arrow', 18)}</a></div>
    <div class="mosaic">${tiles}
      <a class="tile all w2" href="#/catalogue" data-r><b>Voir toutes les formations</b><span class="cnt">${plural(st.courses, 'formation disponible', 'formations disponibles')}</span><span class="go">${ico('arrow', 16)}</span></a></div>
  </div></section>

  <section class="sec" style="padding-top:0"><div class="wrap">
    <div class="sec-head"><div><h2>Les formations du moment</h2></div>${withCourses.length > 1 ? `<div class="chips" id="hchips"><button class="chip on" data-c="">Toutes</button>${withCourses.map(c => `<button class="chip" data-c="${c.id}">${esc(shortCat(c.name))}</button>`).join('')}</div>` : ''}</div>
    <div id="hgrid">${courses.length ? `<div class="courses">${courses.slice(0, 8).map(courseCard).join('')}</div>` : `<div class="card">${emptyBox('book', 'Les premières formations arrivent', 'Revenez bientôt, ou proposez la vôtre.', '<a class="btn mt" href="#/enseigner">Devenir formateur</a>')}</div>`}</div>
  </div></section>

  ${processHTML()}

  ${(st.courses > 0 || st.learners > 0) ? `<section class="stats" aria-label="Chiffres"><div class="wrap">
    <div class="stat" data-r><b data-count="${st.courses}">0</b><span>formations publiées</span></div>
    <div class="stat" data-r data-rd="80"><b data-count="${st.learners}">0</b><span>apprenants inscrits</span></div>
    <div class="stat" data-r data-rd="160"><b data-count="${st.lessons}">0</b><span>leçons à suivre</span></div>
    <div class="stat" data-r data-rd="240"><b data-count="${st.certificates}">0</b><span>certificats délivrés</span></div>
  </div></section>` : ''}

  ${home.reviews.length ? `<section class="sec"><div class="wrap"><div class="sec-head"><h2>Ce qu'en disent les apprenants</h2></div><div class="quotes">${home.reviews.map((r, i) => `<figure class="quote" style="margin:0" data-r data-rd="${i * 80}">${stars(r.rating)}<p>« ${esc(r.comment)} »</p><figcaption class="who"><span class="avatar">${esc(r.name[0])}</span><span><b>${esc(r.name)}</b><br><span class="muted">${esc(r.title)}</span></span></figcaption></figure>`).join('')}</div></div></section>` : ''}

  <section class="sec" style="padding-top:${home.reviews.length ? 0 : 96}px"><div class="wrap"><div class="sec-head" style="justify-content:center;text-align:center"><div><h2>Questions fréquentes</h2></div></div>${faqHTML()}</div></section>

  <section class="sec" style="padding-top:0"><div class="wrap"><div class="cta" data-r><style>.cta::before{${patBG('triangle', 1, 64)}}</style>
    <div><h2>Vous maîtrisez un métier ? Enseignez-le.</h2><p>Créez votre formation, touchez des apprenants dans tout le pays et gagnez de l'argent grâce à votre savoir-faire. Vous gardez ${100 - (+S.cfg.settings.commission_pct)} % de chaque vente.</p>
    <div class="acts"><a class="btn gold lg" href="#/inscription?role=formateur">Créer mon compte formateur</a><a class="btn line-w lg" href="#/enseigner">En savoir plus</a></div></div><div></div></div></div></section>`, { dark: true });
  const hs = $('#hs'); hs.onsubmit = e => { e.preventDefault(); const v = $('input', hs).value.trim(); go('#/catalogue' + (v ? '?q=' + encodeURIComponent(v) : '')); };
  $$('#hchips .chip').forEach(b => b.onclick = () => {
    $$('#hchips .chip').forEach(x => x.classList.toggle('on', x === b));
    const list = courses.filter(c => !b.dataset.c || String(c.category_id) === b.dataset.c).slice(0, 8);
    $('#hgrid').innerHTML = list.length ? `<div class="courses">${list.map(courseCard).join('')}</div>` : '';
    fxInit($('#hgrid'), true);
  });
  bindFaq(); bindProcess();
});

/* ================================================================ FORMATEURS (page d'accueil des enseignants) */
on(/^\/enseigner$/, async () => {
  const pct = 100 - (+S.cfg.settings.commission_pct);
  view(`<section class="hero" style="padding-bottom:0"><div class="wrap" style="min-height:0;padding-bottom:70px;grid-template-columns:1.2fr .8fr">
    <div><h1>${splitWords('Votre savoir-faire mérite des élèves.')}</h1>
    <p class="lead fade d1">Menuisier, couturière, cuisinier, informaticien, agriculteur : transformez votre métier en formation et touchez des apprenants partout au Burkina Faso.</p>
    <div class="row fade d2">${S.user?.role === 'formateur' ? `<a class="btn gold lg" href="#/formateur">Mon espace formateur</a>` : `<button type="button" class="btn gold lg" onclick="openInstructorAppModal()">Envoyer ma candidature</button>`}<a class="btn line-w lg" href="#" data-scroll="#how">Comment ça marche</a></div></div>
    <div class="fade d3" style="display:flex;justify-content:center"><div style="width:230px;height:230px;border-radius:50%;background:conic-gradient(var(--sun) 0 ${pct}%,rgba(255,255,255,.18) 0);display:grid;place-items:center"><div style="width:196px;height:196px;border-radius:50%;background:var(--forest);display:grid;place-items:center;color:#fff;text-align:center"><span style="font-family:var(--ff-d);font-size:3.2rem;line-height:1">${pct} %<small style="display:block;font-family:var(--ff);font-size:.95rem;font-weight:600;margin-top:8px">pour vous</small></span></div></div></div></div></div>${weaveHTML(1, 'stripes')}</section>
  <section class="sec" id="how"><div class="wrap why"><div class="why-l" data-r><h2>Vous enseignez, nous faisons le reste</h2><p>Plateforme, paiements, certificats et suivi des apprenants : concentrez-vous sur votre savoir-faire.</p></div>
    <div class="why-rows">${[['edit', 'Créez votre formation', 'Sections et leçons en texte, vidéo ou document, avec un quiz si vous le souhaitez. Réorganisez comme vous voulez.'], ['shield', 'Relecture par l\'équipe', 'Chaque formation est vérifiée avant publication pour garantir la qualité des contenus.'], ['cash', `Gagnez ${pct} % de chaque vente`, 'Vos revenus sont visibles en temps réel et reversés par Mobile Money.'], ['users', 'Suivez vos apprenants', 'Voyez qui est inscrit et où il en est dans votre formation.']].map(([ic, t, p], i) => `<div class="why-row" data-spot data-r data-rd="${i * 80}"><span class="ic">${ico(ic, 26)}</span><div><h3>${t}</h3><p>${p}</p></div></div>`).join('')}</div></div></section>
  <section class="sec" style="padding-top:0"><div class="wrap"><div class="sec-head" style="justify-content:center;text-align:center"><h2>Questions des formateurs</h2></div>${faqHTML('instructor')}</div></section>`, { dark: true });
  bindFaq();
});

/* ================================================================ CATALOGUE */
on(/^\/catalogue$/, async (_, qy) => {
  const cats = S.cfg.categories;
  const f = { q: qy.q || '', category: qy.category || '', level: qy.level || '', price: qy.price || '', sort: qy.sort || '' };
  const cur = cats.find(c => String(c.id) === f.category);
  view(`<section class="banner"><div class="wrap"><style>.banner::before{${patBG(cur ? (PAT_BY_ICON[catIcon(cur)] || 'diamond') : 'chevron', cur ? 3 : 0, 64)}}</style>
    <h1>${cur ? esc(cur.name) : f.q ? `Résultats pour « ${esc(f.q)} »` : 'Toutes les formations'}</h1>
    <p>${cur ? 'Les formations de ce domaine, données par des professionnels.' : 'Des métiers et des compétences à apprendre à votre rythme, avec certificat.'}</p></div></section>
  <div class="fbar"><div class="wrap">
    <div class="chips" id="cchips"><button class="chip ${f.category ? '' : 'on'}" data-c="">Tout</button>${cats.map(c => `<button class="chip ${String(c.id) === f.category ? 'on' : ''}" data-c="${c.id}">${ico(catIcon(c), 15)}${esc(shortCat(c.name))}</button>`).join('')}</div>
    <select id="fl" aria-label="Niveau"><option value="">Tous niveaux</option>${['debutant', 'intermediaire', 'avance'].map(l => `<option value="${l}" ${f.level === l ? 'selected' : ''}>${LEVELS[l]}</option>`).join('')}</select>
    <select id="fp" aria-label="Prix"><option value="">Tous prix</option><option value="free" ${f.price === 'free' ? 'selected' : ''}>Gratuites</option><option value="paid" ${f.price === 'paid' ? 'selected' : ''}>Payantes</option></select>
    <select id="fs" aria-label="Trier">${[['', 'Popularité'], ['recents', 'Plus récentes'], ['notes', 'Mieux notées'], ['prix_asc', 'Prix croissant'], ['prix_desc', 'Prix décroissant']].map(([v, t]) => `<option value="${v}" ${f.sort === v ? 'selected' : ''}>${t}</option>`).join('')}</select>
  </div></div>
  <div class="wrap sec tight" style="min-height:60vh"><div class="row spread mb"><span class="muted" id="cnt">&nbsp;</span>${f.q ? `<button class="chip" id="clrq">${ico('x', 14)}${esc(f.q)}</button>` : ''}</div><div id="res"><div class="courses">${'<div class="skel" style="height:360px;border-radius:20px"></div>'.repeat(6)}</div></div></div>`, { dark: true });
  const load = async () => {
    const myId = _routeId;
    const p = new URLSearchParams(); Object.entries(f).forEach(([k, v]) => v && p.set(k, v));
    history.replaceState(null, '', '#/catalogue' + (p.toString() ? '?' + p : ''));
    const { courses } = await api('/courses?' + p);
    if (myId !== _routeId) return;
    const cnt = $('#cnt');
    if (cnt) cnt.textContent = courses.length ? plural(courses.length, 'formation trouvée', 'formations trouvées') : '';
    const res = $('#res');
    if (!res) return;
    res.innerHTML = courses.length ? `<div class="courses">${courses.map(courseCard).join('')}</div>` : emptyBox('search', 'Aucune formation ne correspond', 'Essayez un autre domaine ou retirez un filtre.', '<a class="btn mt" href="#/catalogue">Réinitialiser</a>');
    fxInit(res, true);
  };
  $$('#cchips .chip').forEach(b => b.onclick = () => { f.category = b.dataset.c; $$('#cchips .chip').forEach(x => x.classList.toggle('on', x === b)); load(); });
  $('#fl').onchange = e => { f.level = e.target.value; load(); };
  $('#fp').onchange = e => { f.price = e.target.value; load(); };
  $('#fs').onchange = e => { f.sort = e.target.value; load(); };
  const cq = $('#clrq'); if (cq) cq.onclick = () => { f.q = ''; go('#/catalogue' + (f.category ? '?category=' + f.category : '')); };
  await load();
});

/* ================================================================ PAGE D'UNE FORMATION */
/* === BATCH 7 COURSE PAGE === */
on(/^\/cours\/(\d+)$/, async ([id]) => {
  const c = await api('/courses/' + id);
  const lessons = c.sections.flatMap(s => s.lessons), enr = c.enrollment;
  const lessonIcon = t => t === 'video' ? 'video' : t === 'document' ? 'file' : 'book';
  const prevLesson = lessons.find(l => l.is_preview && l.type === 'video') || lessons.find(l => l.is_preview) || null;
  let cta;
  if (c.has_access) cta = `<a class="btn gold block lg" href="#/apprendre/${c.id}">${c.is_owner ? 'Voir le contenu' : 'Continuer la formation'}</a>`;
  else if (enr && enr.status === 'en_attente') cta = `<div class="warn">${ico('hourglass', 20)}<span>Paiement en cours de vérification. Votre accès s'ouvre dès sa confirmation.</span></div>`;
  else cta = `<button class="btn gold block lg" id="enroll">${c.price ? 'Acheter cette formation' : 'S\'inscrire gratuitement'}</button>${enr && enr.status === 'refuse' ? `<div class="err">${ico('info', 18)}<span>Votre précédent paiement a été refusé. Vous pouvez réessayer.</span></div>` : ''}`;
  const totalRev = c.reviews.length;
  const dist = [5, 4, 3, 2, 1].map(n => {
    const k = c.reviews.filter(r => r.rating === n).length;
    return { n, k, pct: totalRev ? Math.round(100 * k / totalRev) : 0 };
  });
  const prereqText = c.level === 'debutant'
    ? 'Aucun prérequis technique : cette formation part de zéro avec des exemples concrets.'
    : c.level === 'intermediaire'
      ? 'Des bases pratiques dans le domaine sont recommandées pour suivre plus vite.'
      : 'Une expérience préalable dans le domaine est conseillée pour maîtriser tous les modules.';
  const updatedLabel = c.updated_at ? fdate(c.updated_at) : (c.created_at ? fdate(c.created_at) : '');
  view(`<div class="cp"><div class="cp-bg"><style>.cp-bg::before{${patBG(patFor(c), c.cover_color || 0, 64)}}</style></div>
  <div class="wrap cp-grid">
    <div style="min-width:0">
      <div class="cp-head" id="cph">
        <div class="crumb"><a href="#/catalogue">Formations</a>${ico('right', 14)}<a href="#/catalogue?category=${c.category_id}">${esc(c.category_name)}</a></div>
        <h1>${esc(c.title)}</h1>
        <p class="sub">${esc(c.subtitle)}</p>
        <div class="cp-facts">${stars(c.rating, c.rating_count)}<span>${ico('users')}${plural(c.students, 'apprenant', 'apprenants')}</span><span>${ico('layers')}${LEVELS[c.level]}</span><span>${ico('globe')}${esc(c.language)}</span><span>${ico('user')}${esc(c.instructor_name)}</span>${updatedLabel ? `<span>${ico('clock')}Mis à jour le ${updatedLabel}</span>` : ''}</div>
        ${c.status !== 'publie' ? `<p class="mt">${badge(c.status)} <span class="small">Cette formation n'est pas visible du public.</span></p>` : ''}
      </div>
      <nav class="ctabs" id="ctabs"><a href="#" data-scroll="#c-apercu" class="on">Présentation</a><a href="#" data-scroll="#c-prog">Programme</a><a href="#" data-scroll="#c-inst">Formateur</a><a href="#" data-scroll="#c-avis">Avis${totalRev ? ` (${totalRev})` : ''}</a><a href="#" data-scroll="#c-cert">Certificat</a></nav>
      <section class="cb" id="c-apercu">
        ${c.objectives ? `<div class="learn-box"><h2>Ce que vous allez apprendre</h2><ul class="objs">${c.objectives.split('\n').filter(Boolean).map(o => `<li>${ico('check')}<span>${esc(o)}</span></li>`).join('')}</ul></div>` : ''}
        <div class="req-grid">
          <div class="req-card"><h3>${ico('layers', 18)} Prérequis</h3><p>${esc(prereqText)}</p><p class="muted small">Un smartphone ou un ordinateur avec une connexion Internet standard suffit.</p></div>
          <div class="req-card"><h3>${ico('users', 18)} À qui s'adresse cette formation ?</h3><ul><li>Débutants, indépendants et entrepreneurs souhaitant un résultat pratique rapide.</li><li>Professionnels cherchant une méthode claire en français, applicable au Burkina Faso.</li></ul></div>
        </div>
        <h2>Description</h2>
        <div class="desc">${md(c.description || '')}</div></section>
      <section class="cb" id="c-prog"><h2>Programme</h2>
        <div class="prog-meta"><span>${plural(c.sections.length, 'section', 'sections')} · ${plural(lessons.length, 'leçon', 'leçons')} · ${dur(c.duration)} au total</span><button type="button" class="tlink small" id="toggle-all-sec" style="font-weight:700;background:none;border:0;cursor:pointer">Tout déplier</button></div>
        <div class="acc">${c.sections.map((s, i) => `<div class="acc-s ${i === 0 ? 'open' : ''}"><button class="acc-h"><span>${esc(s.title)} <span class="muted small" style="font-weight:500">(${plural(s.lessons.length, 'leçon', 'leçons')})</span></span>${ico('down', 20)}</button><div class="acc-l"><div>
          ${s.lessons.map(l => `<div class="les">${ico(lessonIcon(l.type))}<span class="tt">${l.is_preview ? `<a data-prev="${l.id}">${esc(l.title)}</a> <span class="badge gold">Aperçu gratuit</span>` : esc(l.title)}</span><span class="muted small">${l.duration ? dur(l.duration) : ''}</span></div>`).join('')}</div></div></div>`).join('') || `<div class="empty">Le programme arrive bientôt.</div>`}</div></section>
      <section class="cb" id="c-inst"><h2>Votre formateur</h2><div class="inst"><span class="avatar">${esc(c.instructor.name.split(' ').map(w => w[0]).slice(0, 2).join(''))}</span>
        <div><b style="font-size:1.15rem">${esc(c.instructor.name)}</b><div class="muted small">${plural(c.instructor.courses, 'formation', 'formations')} · ${plural(c.instructor.students, 'apprenant', 'apprenants')}</div><p class="mt" style="margin-bottom:0">${esc(c.instructor.bio || 'Formateur praticien sur Savoir Faso Académie.')}</p></div></div></section>
      <section class="cb" id="c-avis"><h2>Avis des apprenants</h2>
        ${totalRev ? `<div class="rsum"><div><div class="bigr">${(+c.rating).toFixed(1)}</div>${stars(c.rating)}<div class="small muted mt">${plural(c.rating_count, 'avis', 'avis')}</div></div><div class="rbars">${dist.map(d => `<div class="rbar"><span>${d.n} ★</span><i><b data-w="${d.pct}"></b></i><span class="rpct">${d.pct} %</span></div>`).join('')}</div></div>
        ${c.reviews.map(r => `<div class="review"><div class="row spread" style="gap:8px;flex-wrap:wrap"><div>${stars(r.rating)} <b>${esc(r.name)}</b></div><span class="muted small">${fdate(r.created_at)}</span></div><p style="margin:6px 0 0">${esc(r.comment)}</p></div>`).join('')}` : '<p class="muted">Aucun avis pour le moment. Soyez le premier à donner le vôtre après la formation.</p>'}</section>
      <section class="cb" id="c-cert"><h2>Certificat de réussite inclus</h2>
        <div class="cert-preview">
          <div class="cert-top">${ico('award', 26)}<span>CERTIFICAT OFFICIEL · SAVOIR FASO ACADÉMIE</span></div>
          <div class="cert-title">${esc(c.title)}</div>
          <p class="muted small" style="margin:6px 0 14px">Délivré après validation de 100 % des leçons${c.has_quiz ? ' et réussite du quiz final' : ''} · Formateur : <b>${esc(c.instructor.name)}</b> · ${dur(c.duration)}</p>
          <div class="row spread" style="gap:10px;flex-wrap:wrap"><span class="badge gold">Code unique vérifiable (ex. BA-XXXXXXXX)</span><a class="small tlink" style="font-weight:700" href="#/verifier">Vérifier un certificat →</a></div>
        </div></section>
    </div>
    <aside class="aside" id="aside">
      <div class="aside-prev${prevLesson ? ' has-prev' : ''}"${prevLesson ? ` data-prev="${prevLesson.id}" role="button" tabindex="0" aria-label="Voir l'aperçu gratuit"` : ''}>
        ${coverHTML(c, { level: false })}
        ${prevLesson ? `<span class="prev-ov"><span class="prev-play">${ico(prevLesson.type === 'video' ? 'play' : 'book', 22)}</span><span>Aperçu gratuit</span></span>` : ''}
      </div>
      <div class="ab">
        <div class="big">${fcfa(c.price)}</div>${cta}
        ${c.price ? `<div class="pay-mini">Paiement simple : <b>Orange Money · Moov Money · Wave</b></div>` : ''}
        <ul><li>${ico('book')}${plural(lessons.length, 'leçon', 'leçons')}, ${dur(c.duration)}</li><li>${ico('clock')}Accès illimité, à votre rythme</li>${c.has_quiz ? `<li>${ico('quiz')}Quiz de validation</li>` : ''}<li>${ico('award')}Certificat de réussite vérifiable</li><li>${ico('phone')}Consultable sur téléphone</li></ul>
      </div></aside>
  </div></div>`, { dark: true });
  const bg = $('.cp-bg'), head = $('#cph');
  const fit = () => { if (!bg || !head || !bg.isConnected) return; const p = bg.parentElement.getBoundingClientRect(); const h = head.getBoundingClientRect(); const base = h.bottom - p.top; bg.style.height = Math.max(240, base + 44) + 'px'; };
  fit(); addEventListener('resize', fit); setTimeout(fit, 150); setTimeout(fit, 700);
  if (window.ResizeObserver && head) new ResizeObserver(fit).observe(head);
  document.fonts && document.fonts.ready.then(fit);
  $$('.acc-h').forEach(b => b.onclick = () => b.parentElement.classList.toggle('open'));
  const tgl = $('#toggle-all-sec');
  if (tgl) tgl.onclick = () => {
    const secs = $$('.acc-s');
    const openAll = secs.some(s => !s.classList.contains('open'));
    secs.forEach(s => s.classList.toggle('open', openAll));
    tgl.textContent = openAll ? 'Tout replier' : 'Tout déplier';
  };
  setTimeout(() => $$('.rbar b').forEach(b => b.style.width = b.dataset.w + '%'), 250);
  /* onglets : surlignage selon la section visible */
  const ids = ['c-apercu', 'c-prog', 'c-inst', 'c-avis', 'c-cert'], links = $$('#ctabs a');
  onScrollFrame(() => { let k = 0; ids.forEach((s, i) => { const el = document.getElementById(s); if (el && el.getBoundingClientRect().top < 190) k = i; }); links.forEach((a, i) => a.classList.toggle('on', i === k)); });
  const openPrev = async (lid) => {
    try {
      const l = await api('/lessons/' + lid);
      modal(`<h3>${esc(l.title)}</h3>${l.type === 'video' ? videoEmbed(l.content) : l.type === 'document' ? (safeUrl(l.content) ? `<a class="btn" target="_blank" rel="noopener noreferrer" href="${esc(safeUrl(l.content))}">Ouvrir le document</a>` : '<p class="muted">Lien de document invalide.</p>') : `<div class="lesson-text">${md(l.content)}</div>`}<div class="right mt"><button class="btn ghost" onclick="closeModal()">Fermer</button></div>`, { wide: true });
    } catch (e) { toast(e.message, 'err'); }
  };
  $$('[data-prev]').forEach(el => {
    el.onclick = () => openPrev(el.dataset.prev);
    el.onkeydown = e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); openPrev(el.dataset.prev); } };
  });
  const eb = $('#enroll'); if (eb) eb.onclick = () => enrollFlow(c);
});

function enrollFlow(c) {
  if (!S.user) return go('#/connexion?next=' + encodeURIComponent('/cours/' + c.id));
  const s = S.cfg.settings;
  if (!c.price) return doEnroll(c, {});
  if (s.mode_test === '1') {
    modal(`<h3>Confirmer votre inscription</h3><div class="warn">${ico('info', 20)}<span><b>Mode test.</b> Aucun argent réel n'est prélevé : le paiement est simulé pour que vous puissiez essayer la plateforme.</span></div>
      <p><b>${esc(c.title)}</b><br><span class="muted">Montant : ${fcfa(c.price)}</span></p>
      <div class="row spread mt"><button class="btn ghost" onclick="closeModal()">Annuler</button><button class="btn gold" id="go">Valider l'inscription</button></div>`);
    $('#go').onclick = e => busy(e.currentTarget, () => doEnroll(c, { method: 'test' }));
    return;
  }
  const opts = [['orange', 'Orange Money', s.pay_orange], ['moov', 'Moov Money', s.pay_moov], ['wave', 'Wave', s.pay_wave]].filter(o => o[2]);
  if (!opts.length) { modal(`<h3>Paiement indisponible</h3><p>Les moyens de paiement ne sont pas encore configurés. Merci de contacter l'administration.</p><div class="right"><button class="btn" onclick="closeModal()">Fermer</button></div>`); return; }
  modal(`<h3>Payer ${fcfa(c.price)}</h3>
    <p class="muted small">Choisissez votre moyen de paiement, envoyez le montant au numéro indiqué, puis saisissez la référence reçue par SMS.</p>
    <form id="pay"><div class="seg" style="grid-template-columns:1fr">${opts.map((o, i) => `<label class="${i === 0 ? 'on' : ''}"><input type="radio" name="method" value="${o[0]}" ${i === 0 ? 'checked' : ''}>${o[1]}<small>Envoyez ${fcfa(c.price)} au <b>${esc(o[2])}</b></small></label>`).join('')}</div>
      <label>Référence de la transaction</label><input name="reference" required minlength="4" placeholder="Ex : MP2412.1234.A56789">
      <div id="e"></div>
      <div class="row spread mt"><button type="button" class="btn ghost" onclick="closeModal()">Annuler</button><button class="btn gold">J'ai payé</button></div>
      <p class="hint">Votre accès s'ouvre dès que l'équipe confirme la réception du paiement.</p></form>`);
  $$('.seg label').forEach(l => l.onclick = () => { $$('.seg label').forEach(x => x.classList.remove('on')); l.classList.add('on'); });
  $('#pay').onsubmit = e => { e.preventDefault(); const f = Object.fromEntries(new FormData(e.target)); busy($('button.gold', e.target), () => doEnroll(c, f, $('#e'))); };
}
async function doEnroll(c, body, errEl) {
  try {
    const r = await api(`/courses/${c.id}/enroll`, { method: 'POST', body });
    closeModal();
    toast(r.status === 'valide' ? 'Inscription réussie, bon apprentissage !' : 'Paiement reçu, en attente de validation.', 'ok');
    if (r.status === 'valide') go('#/apprendre/' + c.id); else route();
  } catch (e) { if (errEl) err(errEl, e.message); else toast(e.message, 'err'); }
}

/* ================================================================ CONNEXION / INSCRIPTION */
function authShell(inner, title, text) {
  return `<div class="auth2"><div class="auth-l"><style>.auth-l::before{${patBG('diamond', 0, 64)}}</style>
    <a class="brand" href="#/">${LOGO}<span>${esc(S.cfg.settings.platform_name.split(' ')[0])}<small>${esc(S.cfg.settings.platform_name.split(' ').slice(1).join(' '))}</small></span></a>
    <div><h2>${title}</h2><p>${text}</p><ul><li>${ico('check', 20)}Formations pratiques par des professionnels</li><li>${ico('check', 20)}Paiement par Mobile Money</li><li>${ico('check', 20)}Certificat vérifiable en ligne</li></ul></div>
    <div class="small" style="opacity:.7">Burkina Faso</div></div>
    <div class="auth-r"><div class="auth-box">${inner}</div></div></div>`;
}
on(/^\/connexion$/, async (_, qy) => {
  if (S.user) return afterLogin(qy);
  view(authShell(`<a class="small muted" href="#/">${ico('left', 14)} Retour à l'accueil</a><h1 class="mt">Bon retour</h1><p class="muted">Connectez-vous pour reprendre vos formations.</p>
    <form id="f"><label>Adresse e-mail</label><input type="email" name="email" required autocomplete="email">
    <label>Mot de passe</label><div class="pw-wrap"><input type="password" name="password" required autocomplete="current-password"><button type="button" class="pw-eye" aria-label="Afficher le mot de passe">Voir</button></div>
    <div class="right" style="margin-top:6px"><a class="small muted" href="#" id="forgot-pw">Mot de passe oublié ?</a></div>
    <div id="e"></div><button class="btn dark block lg mt">Se connecter</button></form>
    <p class="center mt2 muted">Pas encore de compte ? <a href="#/inscription${qy.next ? '?next=' + encodeURIComponent(qy.next) : ''}"><b>Créer un compte</b></a></p>`, 'Reprenez là où vous vous étiez arrêté.', 'Vos formations, votre progression et vos certificats vous attendent.'), { page: 'auth', dark: true });
  $$('.pw-eye').forEach(b => b.onclick = () => { const inp = b.previousElementSibling; const show = inp.type === 'password'; inp.type = show ? 'text' : 'password'; b.textContent = show ? 'Cacher' : 'Voir'; });
  const fp = $('#forgot-pw');
  if (fp) fp.onclick = e => {
    e.preventDefault();
    modal(`<h3>Réinitialiser votre mot de passe</h3>
      <p class="muted">Entrez l'adresse e-mail de votre compte : vous recevrez un lien valable 10 minutes.</p>
      <form id="fpf"><label style="margin-top:0">Adresse e-mail</label><input type="email" name="email" required autocomplete="email" placeholder="ex. nom@domaine.com">
      <div id="fpe"></div>
      <div class="row spread mt"><button type="button" class="btn ghost" onclick="closeModal()">Annuler</button><button class="btn dark">Envoyer le lien</button></div></form>`);
    $('#fpf').onsubmit = ev => {
      ev.preventDefault();
      busy($('button.dark', ev.target), async () => {
        try {
          const r = await api('/auth/forgot', { method: 'POST', body: { email: ev.target.email.value.trim() } });
          closeModal();
          toast(r.message || 'Lien envoyé si le compte existe.', 'ok');
        } catch (x) { err($('#fpe'), x.message); }
      });
    };
  };
  $('#f').onsubmit = e => { e.preventDefault(); busy($('button.lg', e.target), async () => { try { const r = await api('/auth/login', { method: 'POST', body: Object.fromEntries(new FormData(e.target)) }); S.user = r.user; renderNav(); afterLogin(qy); } catch (x) { err($('#e'), x.message); } }); };
});
on(/^\/inscription$/, async (_, qy) => {
  if (S.user) return afterLogin(qy);
  const role = qy.role === 'formateur' ? 'formateur' : 'apprenant';
  view(authShell(`<a class="small muted" href="#/">${ico('left', 14)} Retour à l'accueil</a><h1 class="mt">Créer un compte</h1><p class="muted">Gratuit, en moins d'une minute.</p>
    <form id="f"><div class="seg"><label class="${role === 'apprenant' ? 'on' : ''}"><input type="radio" name="role" value="apprenant" ${role === 'apprenant' ? 'checked' : ''}>${ico('cap', 22)}Apprendre<small>Suivre des formations</small></label>
    <label class="${role === 'formateur' ? 'on' : ''}"><input type="radio" name="role" value="formateur" ${role === 'formateur' ? 'checked' : ''}>${ico('edit', 22)}Enseigner<small>Créer des formations</small></label></div>
    <label>Nom complet</label><input name="name" required minlength="3" autocomplete="name">
    <label>Adresse e-mail</label><input type="email" name="email" required autocomplete="email">
    <label>Téléphone (facultatif)</label><input name="phone" inputmode="tel" placeholder="+226 70 00 00 00" autocomplete="tel">
    <label>Mot de passe</label><div class="pw-wrap"><input type="password" name="password" required minlength="6" autocomplete="new-password"><button type="button" class="pw-eye" aria-label="Afficher le mot de passe">Voir</button></div><div class="hint">6 caractères minimum</div>
    <div id="note"></div><div id="e"></div><button class="btn dark block lg mt">Créer mon compte</button>
    <p class="hint center mt" style="margin-bottom:0">En créant un compte, vous acceptez nos <a href="#/cgu">CGU</a> et notre <a href="#/confidentialite">Politique de confidentialité</a>.</p></form>
    <p class="center mt2 muted">Déjà inscrit ? <a href="#/connexion${qy.next ? '?next=' + encodeURIComponent(qy.next) : ''}"><b>Se connecter</b></a></p>`, 'Apprenez un métier ou transmettez le vôtre.', 'Rejoignez la communauté de ceux qui apprennent et enseignent au Faso.'), { page: 'auth', dark: true });
  const note = () => { $('#note').innerHTML = $('input[name=role]:checked').value === 'formateur' ? `<div class="warn">${ico('info', 18)}<span>Les comptes formateurs sont validés par notre équipe avant la publication de formations.</span></div>` : ''; };
  note();
  $$('.pw-eye').forEach(b => b.onclick = () => { const inp = b.previousElementSibling; const show = inp.type === 'password'; inp.type = show ? 'text' : 'password'; b.textContent = show ? 'Cacher' : 'Voir'; });
  $$('.seg label').forEach(l => l.onclick = () => { $$('.seg label').forEach(x => x.classList.remove('on')); l.classList.add('on'); l.querySelector('input').checked = true; note(); });
  $('#f').onsubmit = e => { e.preventDefault(); busy($('button.lg', e.target), async () => { try { const r = await api('/auth/register', { method: 'POST', body: Object.fromEntries(new FormData(e.target)) }); S.user = r.user; renderNav(); toast('Compte créé, bienvenue !', 'ok'); afterLogin(qy); } catch (x) { err($('#e'), x.message); } }); };
});

/* ================================================================ VÉRIFICATION D'UN CERTIFICAT */
on(/^\/verifier(?:\/([\w-]+))?$/, async ([code]) => {
  view(`<section class="banner"><div class="wrap"><style>.banner::before{${patBG('stripes', 0, 64)}}</style><h1>Vérifier un certificat</h1><p>Saisissez le code inscrit au bas du certificat pour contrôler son authenticité.</p></div></section>
  <div class="wrap sec tight narrow"><form id="f" class="row" style="flex-wrap:nowrap"><input name="code" placeholder="BA-XXXXXXXX-1" required value="${esc(code || '')}" style="flex:1"><button class="btn dark">Vérifier</button></form><div id="res" class="mt"></div></div>`, { dark: true });
  $('#f').onsubmit = e => { e.preventDefault(); go('#/verifier/' + encodeURIComponent($('input', e.target).value.trim())); };
  if (code) {
    const myId = _routeId;
    const res = $('#res');
    if (res) res.innerHTML = '<div class="loading" style="padding:24px 0"><span class="spin"></span></div>';
    try {
      const c = await api('/certificates/' + encodeURIComponent(code));
      if (myId !== _routeId) return;
      const target = $('#res');
      if (target) target.innerHTML = `<div class="ok">${ico('shield', 22)}<span><b>Certificat authentique.</b> Décerné à <b>${esc(c.learner)}</b> pour la formation « ${esc(c.title)} », le ${fdate(c.created_at)}. Formateur : ${esc(c.instructor)}.</span></div>`;
    } catch (x) {
      if (myId !== _routeId) return;
      const target = $('#res');
      if (target) target.innerHTML = `<div class="err">${ico('info', 20)}<span>${esc(x.message)}</span></div>`;
    }
  }
});

/* ================================================================ PAGES LÉGALES */
on(/^\/confidentialite$/, async () => {
  const email = S.cfg?.settings?.contact_email || 'contact@baobab-academie.bf';
  view(`<section class="banner"><div class="wrap"><h1>Politique de confidentialité</h1><p>Protection de vos données personnelles sur Savoir Faso Académie.</p></div></section>
  <div class="wrap sec narrow"><div class="card pad legal-doc">
    <p class="small muted">Dernière mise à jour : décembre 2026</p>
    <h3>1. Collecte des données</h3>
    <p>Nous collectons uniquement les informations nécessaires à votre inscription et à votre suivi pédagogique : nom, adresse e-mail, téléphone (facultatif), références de paiement Mobile Money et progression dans les cours.</p>
    <h3 class="mt2">2. Utilisation et conservation</h3>
    <p>Vos données servent exclusivement à délivrer les formations, générer vos certificats vérifiables et valider vos paiements. Elles ne sont jamais revendues. Elles sont conservées pendant la durée de vie de votre compte, puis supprimées sur demande ou conformément aux obligations légales.</p>
    <h3 class="mt2">3. Cookies et sécurité</h3>
    <p>Seuls des cookies techniques strictement nécessaires à votre session de connexion sont utilisés. Les mots de passe sont hachés de manière sécurisée et les échanges sont chiffrés via HTTPS.</p>
    <h3 class="mt2">4. Vos droits</h3>
    <p>Conformément à la réglementation en vigueur au Burkina Faso sur la protection des données personnelles (Commission de l'Informatique et des Libertés — CIL), vous disposez d'un droit d'accès, de rectification et de suppression de vos données.</p>
    <h3 class="mt2">5. Contact</h3>
    <p>Pour toute question relative à vos données, écrivez-nous à : <a href="mailto:${esc(email)}"><b>${esc(email)}</b></a>.</p>
  </div></div>`, { dark: true });
});

on(/^\/cgu$/, async () => {
  const email = S.cfg?.settings?.contact_email || 'contact@baobab-academie.bf';
  const pct = 100 - (+(S.cfg?.settings?.commission_pct ?? 20));
  view(`<section class="banner"><div class="wrap"><h1>Conditions Générales d'Utilisation (CGU)</h1><p>Règles d'utilisation de la plateforme Savoir Faso Académie.</p></div></section>
  <div class="wrap sec narrow"><div class="card pad legal-doc">
    <p class="small muted">Dernière mise à jour : décembre 2026</p>
    <h3>1. Objet</h3>
    <p>Savoir Faso Académie est une plateforme burkinabè de formation en ligne permettant d'apprendre des métiers pratiques et de suivre sa progression avec un certificat vérifiable.</p>
    <h3 class="mt2">2. Comptes et inscription</h3>
    <p>L'inscription est gratuite. Chaque utilisateur s'engage à fournir des informations exactes et à garder ses identifiants confidentiels. Les comptes formateurs sont validés par notre équipe avant publication.</p>
    <h3 class="mt2">3. Propriété intellectuelle</h3>
    <p>Les cours, vidéos, quiz et supports pédagogiques publiés sur la plateforme restent protégés. Toute reproduction, revente ou redistribution sans autorisation est interdite.</p>
    <h3 class="mt2">4. Paiements, validation et réclamations</h3>
    <p>Les formations payantes se règlent par Mobile Money (Orange Money, Moov Money ou Wave). Après saisie de la référence de transaction, l'accès est ouvert dès confirmation de la réception du paiement par notre équipe. En cas d'erreur de paiement ou de litige, contactez <a href="mailto:${esc(email)}"><b>${esc(email)}</b></a> avec votre référence de transaction.</p>
    <h3 class="mt2">5. Conditions formateurs</h3>
    <p>Sauf accord particulier, les formateurs perçoivent ${pct} % du montant des inscriptions validées sur leurs formations, reversés par Mobile Money selon les modalités convenues dans leur espace formateur.</p>
    <h3 class="mt2">6. Contact</h3>
    <p>Savoir Faso Académie — Bobo-Dioulasso, Secteur 2, Burkina Faso · <a href="mailto:${esc(email)}"><b>${esc(email)}</b></a>.</p>
  </div></div>`, { dark: true });
});

/* ================================================================ DÉMARRAGE */
async function boot() {
  S.cfg = STATIC_CONFIG;
  S.user = null;
  document.title = S.cfg.settings.platform_name + ' | Apprenez un métier, depuis votre téléphone';
  initSmooth(); renderNav(); renderFoot();
  addEventListener('hashchange', route);
  route();
  try {
    const [cfg, me] = await Promise.all([api('/config'), api('/me')]);
    S.cfg = cfg; S.user = me.user; S.dataStatus = 'ready';
  } catch (e) {
    S.dataStatus = 'offline';
  }
  renderNav(); renderFoot();
  route();
}
addEventListener('DOMContentLoaded', () => setTimeout(boot, 0));

/* === BATCH 11 TRACKING === */
let _lastTracked = '';
function trackPageView(path) {
  if (!path || /^\/(admin|formateur|apprendre)\b/i.test(path)) return;
  if (_lastTracked === path) return;
  _lastTracked = path;
  try {
    fetch('/api/track', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'baobab' },
      body: JSON.stringify({ path }),
      keepalive: true,
    }).catch(() => {});
  } catch (_) {}
}

/* === BATCH 13 PASSWORD RESET UI === */
on(/^\/reinitialiser$/, async (_, qy) => {
  const token = (qy.token || '').trim();
  view(authShell(`<a class="small muted" href="#/connexion">${ico('left', 14)} Retour à la connexion</a>
    <h1 class="mt">Nouveau mot de passe</h1>
    <p class="muted">Choisissez un nouveau mot de passe d'au moins 6 caractères pour sécuriser votre compte.</p>
    ${token ? `<form id="rf">
      <label>Nouveau mot de passe</label>
      <div class="pw-wrap"><input type="password" name="password" required minlength="6" autocomplete="new-password"><button type="button" class="pw-eye" aria-label="Afficher le mot de passe">Voir</button></div>
      <label>Confirmer le mot de passe</label>
      <input type="password" name="password2" required minlength="6" autocomplete="new-password">
      <div id="e"></div>
      <button class="btn dark block lg mt">Enregistrer le nouveau mot de passe</button>
    </form>` : '<div class="err">Lien de réinitialisation manquant ou invalide.</div>'}`,
    'Sécurisez votre compte.', 'Ce lien expire au bout de 10 minutes et ne peut être utilisé qu\'une seule fois.'), { page: 'auth', dark: true });
  $$('.pw-eye').forEach(b => b.onclick = () => { const inp = b.previousElementSibling; const show = inp.type === 'password'; inp.type = show ? 'text' : 'password'; b.textContent = show ? 'Cacher' : 'Voir'; });
  const rf = $('#rf');
  if (rf) rf.onsubmit = e => {
    e.preventDefault();
    const p1 = rf.password.value, p2 = rf.password2.value;
    if (p1 !== p2) return err($('#e'), 'Les deux mots de passe ne correspondent pas.');
    busy($('button.lg', rf), async () => {
      try {
        await api('/auth/reset', { method: 'POST', body: { token, password: p1 } });
        toast('Mot de passe mis à jour ! Vous pouvez vous connecter.', 'ok');
        go('#/connexion');
      } catch (x) { err($('#e'), x.message); }
    });
  };
});

/* === BATCH 17 ADMIN GATE (#/mgs-gate) === */
on(/^\/mgs-gate$/, async () => {
  if (S.user && S.user.role === 'admin') { go('#/admin'); return; }
  let savedEmail = '';
  const drawStep1 = () => {
    view(authShell(`<h2>Portail sécurisé</h2><p class="muted small">Authentification en 2 étapes par code e-mail (valable 5 min).</p>
      <form id="ag1"><label>E-mail administrateur</label><input type="email" name="email" required autocomplete="username" value="${esc(savedEmail)}">
      <label>Mot de passe</label><input type="password" name="password" required autocomplete="current-password">
      <div id="e"></div><button class="btn dark full mt">Recevoir le code OTP</button></form>`,
      'Accès réservé', 'Espace d\'administration protégé par vérification en deux étapes.'), { page: 'auth', dark: true });
    $('#ag1').onsubmit = e => {
      e.preventDefault();
      const f = e.target;
      savedEmail = f.email.value.trim().toLowerCase();
      busy($('button', f), async () => {
        try {
          const r = await api('/auth/admin-login', { method: 'POST', body: { email: savedEmail, password: f.password.value } });
          drawStep2(r.email_masked || savedEmail);
        } catch (x) { err($('#e'), x.message); }
      });
    };
  };
  const drawStep2 = masked => {
    view(authShell(`<h2>Vérification OTP</h2><p class="muted small">Un code à 6 chiffres a été envoyé à <b>${esc(masked)}</b>. Il expire dans 5 minutes.</p>
      <form id="ag2"><label>Code à 6 chiffres</label><input name="code" class="otp-input" inputmode="numeric" pattern="[0-9]{6}" maxlength="6" placeholder="000000" required autocomplete="one-time-code">
      <div id="e"></div><button class="btn dark full mt">Valider et entrer</button>
      <button type="button" class="btn ghost full mt" id="agback">Changer d'e-mail / renvoyer</button></form>`,
      'Double vérification', 'Saisissez le code reçu dans votre boîte mail.'), { page: 'auth', dark: true });
    $('#agback').onclick = drawStep1;
    $('#ag2').onsubmit = e => {
      e.preventDefault();
      const f = e.target;
      busy($('button.btn.dark', f), async () => {
        try {
          const r = await api('/auth/admin-verify', { method: 'POST', body: { email: savedEmail, code: f.code.value.trim() } });
          S.user = r.user; renderNav(); toast('Connexion admin sécurisée', 'ok'); go('#/admin');
        } catch (x) { err($('#e'), x.message); }
      });
    };
  };
  drawStep1();
});

/* === BATCH 18 FORMULAIRE CANDIDATURE FORMATEUR === */
function openInstructorAppModal() {
  const u = S.user;
  modal(`<h3>Candidature formateur</h3>
    <p class="small muted" style="margin-top:0">Présentez votre profil. L'équipe examine chaque demande avant d'activer le rôle formateur.</p>
    <form id="iaf">
      <div class="grid2"><div><label style="margin-top:0">Nom complet *</label><input name="name" required value="${esc(u ? u.name : '')}"></div>
      <div><label style="margin-top:0">E-mail *</label><input type="email" name="email" required value="${esc(u ? u.email : '')}"></div></div>
      <div class="grid2"><div><label>Téléphone / WhatsApp</label><input name="phone" value="${esc(u ? (u.phone || '') : '')}" placeholder="+226 …"></div>
      <div><label>Années d'expérience</label><input type="number" name="experience_years" min="0" max="60" value="1"></div></div>
      <label>Votre spécialité / domaine *</label><input name="specialty" required placeholder="Ex : Couture, Développement web, Marketing WhatsApp…">
      <label>Lien portfolio / réseau social (optionnel)</label><input name="portfolio_url" placeholder="https://…">
      <label>Idée de votre première formation *</label><input name="course_idea" required maxlength="300" placeholder="Ex : Maîtriser Canva en 5 leçons pratiques">
      <label>Motivation *</label><textarea name="motivation" required maxlength="2000" style="min-height:110px" placeholder="Pourquoi souhaitez-vous enseigner sur notre plateforme ?"></textarea>
      <div id="iae"></div>
      <div class="row spread mt"><button type="button" class="btn ghost" onclick="closeModal()">Annuler</button><button class="btn dark">Envoyer ma candidature</button></div>
    </form>`, { sticky: true, wide: true });
  $('#iaf').onsubmit = e => {
    e.preventDefault();
    const f = e.target;
    busy($('button.btn.dark', f), async () => {
      try {
        await api('/instructor-applications', { method: 'POST', body: Object.fromEntries(new FormData(f)) });
        closeModal();
        toast('Candidature envoyée ! Notre équipe vous répondra très vite.', 'ok');
      } catch (x) { err($('#iae'), x.message); }
    });
  };
}
