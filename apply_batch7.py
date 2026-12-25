#!/usr/bin/env python3
"""Patch chirurgical Batch 7 (Fiche Cours façon Udemy + fix bandeau chargement) pour Baobab Académie.
Sûr à exécuter plusieurs fois (idempotent). Ne touche pas à STATIC_CONFIG/S.dataStatus.
Usage : python3 apply_batch7.py [--dry-run] [--root .]
"""
import argparse
import pathlib


JS_MARKER = "/* === BATCH 7 COURSE PAGE === */"
CSS_MARKER = "/* === BATCH 7 COURSE PAGE CSS === */"


def replace_once_or_note(content, old, new, label, already_marker=None):
    if already_marker and already_marker in content:
        print(f"  [SKIP] {label} (déjà appliqué)")
        return content, False
    if old in content:
        print(f"  [OK]   {label}")
        return content.replace(old, new, 1), True
    print(f"  [WARN] {label} (motif introuvable — vérifie manuellement)")
    return content, False


NEW_COURSE_VIEW = """/* === BATCH 7 COURSE PAGE === */
on(/^\\/cours\\/(\\d+)$/, async ([id]) => {
  const c = await api('/courses/' + id);
  const lessons = c.sections.flatMap(s => s.lessons), enr = c.enrollment;
  const lessonIcon = t => t === 'video' ? 'video' : t === 'document' ? 'file' : 'book';
  const prevLesson = lessons.find(l => l.is_preview && l.type === 'video') || lessons.find(l => l.is_preview) || null;
  let cta;
  if (c.has_access) cta = `<a class="btn gold block lg" href="#/apprendre/${c.id}">${c.is_owner ? 'Voir le contenu' : 'Continuer la formation'}</a>`;
  else if (enr && enr.status === 'en_attente') cta = `<div class="warn">${ico('hourglass', 20)}<span>Paiement en cours de vérification. Votre accès s'ouvre dès sa confirmation.</span></div>`;
  else cta = `<button class="btn gold block lg" id="enroll">${c.price ? 'Acheter cette formation' : 'S\\'inscrire gratuitement'}</button>${enr && enr.status === 'refuse' ? `<div class="err">${ico('info', 18)}<span>Votre précédent paiement a été refusé. Vous pouvez réessayer.</span></div>` : ''}`;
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
        ${c.objectives ? `<div class="learn-box"><h2>Ce que vous allez apprendre</h2><ul class="objs">${c.objectives.split('\\n').filter(Boolean).map(o => `<li>${ico('check')}<span>${esc(o)}</span></li>`).join('')}</ul></div>` : ''}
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
        <div><b style="font-size:1.15rem">${esc(c.instructor.name)}</b><div class="muted small">${plural(c.instructor.courses, 'formation', 'formations')} · ${plural(c.instructor.students, 'apprenant', 'apprenants')}</div><p class="mt" style="margin-bottom:0">${esc(c.instructor.bio || 'Formateur praticien sur Baobab Académie.')}</p></div></div></section>
      <section class="cb" id="c-avis"><h2>Avis des apprenants</h2>
        ${totalRev ? `<div class="rsum"><div><div class="bigr">${(+c.rating).toFixed(1)}</div>${stars(c.rating)}<div class="small muted mt">${plural(c.rating_count, 'avis', 'avis')}</div></div><div class="rbars">${dist.map(d => `<div class="rbar"><span>${d.n} ★</span><i><b data-w="${d.pct}"></b></i><span class="rpct">${d.pct} %</span></div>`).join('')}</div></div>
        ${c.reviews.map(r => `<div class="review"><div class="row spread" style="gap:8px;flex-wrap:wrap"><div>${stars(r.rating)} <b>${esc(r.name)}</b></div><span class="muted small">${fdate(r.created_at)}</span></div><p style="margin:6px 0 0">${esc(r.comment)}</p></div>`).join('')}` : '<p class="muted">Aucun avis pour le moment. Soyez le premier à donner le vôtre après la formation.</p>'}</section>
      <section class="cb" id="c-cert"><h2>Certificat de réussite inclus</h2>
        <div class="cert-preview">
          <div class="cert-top">${ico('award', 26)}<span>CERTIFICAT OFFICIEL · BAOBAB ACADÉMIE</span></div>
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
      modal(`<h3>${esc(l.title)}</h3>${l.type === 'video' ? videoEmbed(l.content) : l.type === 'document' ? `<a class="btn" target="_blank" href="${esc(l.content)}">Ouvrir le document</a>` : `<div class="lesson-text">${md(l.content)}</div>`}<div class="right mt"><button class="btn ghost" onclick="closeModal()">Fermer</button></div>`, { wide: true });
    } catch (e) { toast(e.message, 'err'); }
  };
  $$('[data-prev]').forEach(el => {
    el.onclick = () => openPrev(el.dataset.prev);
    el.onkeydown = e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); openPrev(el.dataset.prev); } };
  });
  const eb = $('#enroll'); if (eb) eb.onclick = () => enrollFlow(c);
});"""


def patch_app_js(root, dry_run):
    p = root / "public" / "app.js"
    src = p.read_text(encoding="utf-8")
    changed = False

    if JS_MARKER in src:
        print("  [SKIP] app.js: Batch 7 fiche cours déjà appliqué")
    else:
        start_marker = "on(/^\\/cours\\/(\\d+)$/, async ([id]) => {"
        end_marker = "\n\nfunction enrollFlow(c) {"
        i = src.find(start_marker)
        j = src.find(end_marker, i) if i != -1 else -1
        if i != -1 and j != -1:
            src = src[:i] + NEW_COURSE_VIEW + src[j:]
            print("  [OK]   app.js: fiche cours #/cours/:id refaite façon Udemy (aperçu carte, onglet Certificat, prérequis, histogramme %)")
            changed = True
        else:
            print("  [WARN] app.js: bloc #/cours/:id introuvable")

    # Fix bandeau Chargement des données (ligne 314 sur main)
    old_banner = "${S.dataStatus !== 'ready' ? `<div class=\"wrap\"><div class=\"warn\" role=\"status\">${S.dataStatus === 'loading' ? 'Chargement des données… L’accueil reste accessible.' : 'La base de données est indisponible. L’accueil s’affiche sans données.'}</div></div>` : ''}"
    new_banner = "${S.dataStatus !== 'ready' ? `<div class=\"boot-status\" role=\"status\">${S.dataStatus === 'loading' ? 'Chargement des données…' : 'Base temporairement indisponible.'}</div>` : ''}"
    src, c = replace_once_or_note(src, old_banner, new_banner, "app.js: bandeau S.dataStatus passé en notification discrète en bas", 'class="boot-status"')
    changed = changed or c

    if changed and not dry_run:
        p.write_text(src, encoding="utf-8")
    return changed


CSS_BLOCK = """
/* === BATCH 7 COURSE PAGE CSS === */
/* Notification discrète de chargement initial (ne recouvre plus le header) */
.boot-status{position:fixed;left:50%;bottom:18px;transform:translateX(-50%);z-index:90;background:var(--forest);color:#fff;padding:10px 18px;border-radius:999px;font-size:.86rem;font-weight:600;box-shadow:0 16px 40px -12px rgba(0,0,0,.45);border:1px solid rgba(255,255,255,.16);pointer-events:none}

/* Carte d'achat : aperçu gratuit cliquable directement sur la couverture */
.aside-prev{position:relative;overflow:hidden;border-radius:18px 18px 0 0}
.aside-prev.has-prev{cursor:pointer}
.prev-ov{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:8px;background:rgba(10,42,32,.36);color:#fff;font-weight:700;font-size:.92rem;transition:background .25s var(--ease)}
.aside-prev.has-prev:hover .prev-ov{background:rgba(10,42,32,.52)}
.prev-play{width:54px;height:54px;border-radius:50%;background:var(--sun);color:var(--forest);display:flex;align-items:center;justify-content:center;box-shadow:0 12px 28px -8px rgba(0,0,0,.55);transition:transform .25s var(--ease)}
.aside-prev.has-prev:hover .prev-play{transform:scale(1.08)}
.pay-mini{margin:10px 0 2px;padding:8px 10px;border-radius:10px;background:var(--mist);font-size:.8rem;color:var(--muted);text-align:center}

/* Encadré Ce que vous allez apprendre + Prérequis / Public cible */
.learn-box{background:#fff;border:1px solid var(--line);border-radius:18px;padding:24px 26px;margin-bottom:22px}
.learn-box h2{margin-top:0;margin-bottom:16px}
.learn-box .objs{margin-bottom:0}
.req-grid{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin-bottom:24px}
.req-card{background:#fff;border:1px solid var(--line);border-radius:16px;padding:18px 20px}
.req-card h3{display:flex;align-items:center;gap:8px;font-size:1rem;margin:0 0 10px;color:var(--forest)}
.req-card p,.req-card li{font-size:.92rem;color:#2c3c35;margin:0 0 6px}
.req-card ul{margin:0;padding-left:18px}
@media(max-width:720px){.req-grid{grid-template-columns:1fr}}

/* Programme : meta + tout déplier */
.prog-meta{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-bottom:12px;color:var(--muted);font-size:.88rem}

/* Histogramme des avis avec pourcentages */
.rbars{display:flex;flex-direction:column;gap:8px;justify-content:center}
.rbar .rpct{min-width:42px;text-align:right;font-size:.82rem;color:var(--muted);font-weight:600}

/* Mini-aperçu du certificat */
.cert-preview{background:linear-gradient(135deg,#ffffff 0%,#f6f8f4 100%);border:2px solid var(--sun);border-radius:18px;padding:24px 26px;position:relative;overflow:hidden;box-shadow:0 18px 40px -28px rgba(10,42,32,.35)}
.cert-top{display:flex;align-items:center;gap:9px;font-size:.78rem;font-weight:800;letter-spacing:.08em;color:var(--green);margin-bottom:10px}
.cert-title{font-family:var(--ff-d);font-size:1.38rem;line-height:1.2;color:var(--forest)}
"""


def patch_style_css(root, dry_run):
    p = root / "public" / "style.css"
    src = p.read_text(encoding="utf-8")
    if CSS_MARKER in src:
        print("  [SKIP] style.css: bloc Batch 7 déjà présent")
        return False
    src = src.rstrip() + "\n" + CSS_BLOCK
    print("  [OK]   style.css: ajout styles Batch 7 (aperçu vidéo, learn-box, req-grid, cert-preview, boot-status)")
    if not dry_run:
        p.write_text(src, encoding="utf-8")
    return True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--root", default=".")
    args = parser.parse_args()
    root = pathlib.Path(args.root).resolve()

    print(f"Application Batch 7 sur {root} (dry_run={args.dry_run})")
    results = [
        patch_app_js(root, args.dry_run),
        patch_style_css(root, args.dry_run),
    ]
    print(f"Terminé — {sum(results)} fichier(s) modifié(s).")


if __name__ == "__main__":
    main()
