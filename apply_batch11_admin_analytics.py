#!/usr/bin/env python3
"""Patch chirurgical Batch 11 (Admin + Analytics visiteurs) :
1. Analytics visiteurs 1st-party sans cookie (page_views + POST /api/track + GET /api/admin/analytics + KPIs/graphe/top cours dans #/admin).
2. Modération centralisée Discussions Q&R (#/admin/discussions + GET /api/admin/discussions).
3. Export CSV (UTF-8 BOM Excel) sur Paiements, Utilisateurs et Reversements.
4. Motif de refus sur les paiements (enrollments.reject_reason + modale propre).
5. Édition complète d'une catégorie (nom + icône dans une modale au lieu de prompt()).

Idempotent. Usage : python3 apply_batch11_admin_analytics.py [--dry-run] [--root .]
"""
import argparse
import pathlib


SERVER_MARKER = "# === BATCH 11 ADMIN & ANALYTICS ==="
APP_MARKER = "/* === BATCH 11 TRACKING === */"
DASH_MARKER = "/* === BATCH 11 ADMIN ENHANCEMENTS === */"


def replace_once_or_note(content, old, new, label, already_marker=None):
    if already_marker and already_marker in content:
        print(f"  [SKIP] {label} (déjà appliqué)")
        return content, False
    if old in content:
        print(f"  [OK]   {label}")
        return content.replace(old, new, 1), True
    print(f"  [WARN] {label} (motif introuvable — vérifie manuellement)")
    return content, False


SERVER_SQLITE_TABLE = """CREATE TABLE IF NOT EXISTS page_views(
  id INTEGER PRIMARY KEY AUTOINCREMENT, day TEXT NOT NULL, path TEXT NOT NULL,
  course_id INTEGER REFERENCES courses(id) ON DELETE SET NULL,
  visitor_hash TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS i_pv_day_path ON page_views(day, path);"""

SERVER_ROUTES = """
# === BATCH 11 ADMIN & ANALYTICS ===
@route("POST", "/api/track")
def api_track(ctx):
    raw_path = ctx.s("path", "/", 200).strip() or "/"
    if not raw_path.startswith("/"):
        raw_path = "/" + raw_path
    low = raw_path.lower()
    if low.startswith(("/admin", "/formateur", "/apprendre", "/api/")):
        return {"ok": True, "ignored": True}
    clean_path = raw_path.split("?", 1)[0][:120] or "/"
    cid = None
    m = re.match(r"^/cours/(\\d+)", clean_path)
    if m:
        candidate = int(m.group(1))
        if q1("SELECT 1 FROM courses WHERE id=?", (candidate,)):
            cid = candidate
    day = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
    ip = (ctx.h.headers.get("X-Forwarded-For") or "").split(",")[0].strip() or getattr(ctx.h, "client_address", ("unknown", 0))[0]
    ua = (ctx.h.headers.get("User-Agent") or "")[:200]
    salt = os.environ.get("ANALYTICS_SALT", "sfa-pv-salt")
    vhash = hashlib.sha256(f"{day}|{ip}|{ua}|{salt}".encode("utf-8")).hexdigest()[:20]
    try:
        ex("INSERT INTO page_views(day,path,course_id,visitor_hash,created_at) VALUES(?,?,?,?,?)",
           (day, clean_path, cid, vhash, now()))
    except Exception:
        return {"ok": False}
    return {"ok": True}


@route("GET", "/api/admin/analytics", "admin")
def api_a_analytics(ctx):
    now_utc = datetime.datetime.now(datetime.timezone.utc)
    today = now_utc.strftime("%Y-%m-%d")
    d7 = (now_utc - datetime.timedelta(days=6)).strftime("%Y-%m-%d")
    d14 = (now_utc - datetime.timedelta(days=13)).strftime("%Y-%m-%d")
    d30 = (now_utc - datetime.timedelta(days=29)).strftime("%Y-%m-%d")
    uv_today = q1("SELECT COUNT(DISTINCT visitor_hash) AS n FROM page_views WHERE day=?", (today,))["n"]
    uv_7 = q1("SELECT COUNT(DISTINCT visitor_hash) AS n FROM page_views WHERE day>=?", (d7,))["n"]
    uv_30 = q1("SELECT COUNT(DISTINCT visitor_hash) AS n FROM page_views WHERE day>=?", (d30,))["n"]
    views_30 = q1("SELECT COUNT(*) AS n FROM page_views WHERE day>=?", (d30,))["n"]
    enr_30 = q1("SELECT COUNT(*) AS n FROM enrollments WHERE status='valide' AND substr(created_at,1,10)>=?", (d30,))["n"]
    conv_30 = round((100.0 * enr_30 / uv_30), 1) if uv_30 else 0.0
    days = q(
        "SELECT day AS d, COUNT(DISTINCT visitor_hash) AS n, COUNT(*) AS views "
        "FROM page_views WHERE day>=? GROUP BY day ORDER BY day",
        (d14,),
    )
    top_viewed = q(
        "SELECT c.id, c.title, COUNT(pv.id) AS views, COUNT(DISTINCT pv.visitor_hash) AS visitors, "
        "(SELECT COUNT(*) FROM enrollments e WHERE e.course_id=c.id AND e.status='valide') AS students "
        "FROM courses c LEFT JOIN page_views pv ON pv.course_id=c.id AND pv.day>=? "
        "WHERE c.status='publie' GROUP BY c.id, c.title ORDER BY visitors DESC, views DESC LIMIT 6",
        (d30,),
    )
    return {
        "today": uv_today,
        "last7": uv_7,
        "last30": uv_30,
        "views30": views_30,
        "enrollments30": enr_30,
        "conversion30": conv_30,
        "days": days,
        "top_viewed": top_viewed,
    }


@route("GET", "/api/admin/discussions", "admin")
def api_a_discussions(ctx):
    search = ctx.query.get("q", "").strip()
    conds, args = [], []
    if search:
        like = f"%{search}%"
        conds.append("(LOWER(d.body) LIKE LOWER(?) OR LOWER(u.name) LIKE LOWER(?) OR LOWER(c.title) LIKE LOWER(?))")
        args.extend([like, like, like])
    where = (" WHERE " + " AND ".join(conds)) if conds else ""
    rows = q(
        "SELECT d.id, d.course_id, d.user_id, d.parent_id, d.body, d.created_at, "
        "u.name AS author_name, u.role AS author_role, c.title AS course_title "
        "FROM discussions d JOIN users u ON u.id=d.user_id JOIN courses c ON c.id=d.course_id"
        + where + " ORDER BY d.id DESC LIMIT 120",
        tuple(args),
    )
    return {"discussions": rows}
"""


def patch_server_py(root, dry_run):
    p = root / "server.py"
    src = p.read_text(encoding="utf-8")
    changed = False

    # 1) Table SQLite page_views
    old_idx = "CREATE INDEX IF NOT EXISTS i_enr_course ON enrollments(course_id);"
    new_idx = old_idx + "\n" + SERVER_SQLITE_TABLE
    src, c = replace_once_or_note(src, old_idx, new_idx, "server.py: table SQLite page_views", "CREATE TABLE IF NOT EXISTS page_views")
    changed = changed or c

    # 2) Colonne SQLite reject_reason dans enrollments
    old_enr = "  created_at TEXT NOT NULL, UNIQUE(user_id, course_id));"
    new_enr = "  reject_reason TEXT DEFAULT '', created_at TEXT NOT NULL, UNIQUE(user_id, course_id));"
    src, c = replace_once_or_note(src, old_enr, new_enr, "server.py: colonne SQLite reject_reason", "reject_reason TEXT")
    changed = changed or c

    # 3) Ajout page_views au RETURNING ID de ex()
    if '"page_views"' in src:
        print("  [SKIP] server.py: page_views déjà dans RETURNING ID")
    else:
        for old_set in (
            '"discussions", "staff_messages"}',
            '"quiz_attempts", "payouts"}',
        ):
            if old_set in src:
                new_set = old_set[:-1] + ', "page_views"}'
                src = src.replace(old_set, new_set, 1)
                print("  [OK]   server.py: ajout page_views au RETURNING ID")
                changed = True
                break
        else:
            print("  [WARN] server.py: set RETURNING ID introuvable")

    # 4) Motif de refus dans POST /api/admin/payments/:id/decision
    old_dec = '    ex("UPDATE enrollments SET status=? WHERE id=?", (d, e["id"]))'
    new_dec = '    reason = ctx.s("note", maxlen=300) if d == "refuse" else ""\n    ex("UPDATE enrollments SET status=?, reject_reason=? WHERE id=?", (d, reason, e["id"]))'
    src, c = replace_once_or_note(src, old_dec, new_dec, "server.py: enregistrement reject_reason sur décision paiement", "reject_reason=?")
    changed = changed or c

    # 5) Inclure e.reject_reason dans GET /api/admin/payments
    old_pay_sel = "e.reference,e.created_at,e.commission_pct,"
    new_pay_sel = "e.reference,e.reject_reason,e.created_at,e.commission_pct,"
    src, c = replace_once_or_note(src, old_pay_sel, new_pay_sel, "server.py: exposition reject_reason dans GET /api/admin/payments", "e.reject_reason")
    changed = changed or c

    # 6) Routes Batch 11
    if SERVER_MARKER in src:
        print("  [SKIP] server.py: routes Batch 11 déjà ajoutées")
    else:
        anchor = "# ---------------------------------------------------------------- données de démonstration"
        if anchor in src:
            src = src.replace(anchor, SERVER_ROUTES + "\n\n" + anchor, 1)
            print("  [OK]   server.py: ajout /api/track, /api/admin/analytics, /api/admin/discussions")
            changed = True
        else:
            print("  [WARN] server.py: ancre 'données de démonstration' introuvable")

    if changed and not dry_run:
        p.write_text(src, encoding="utf-8")
    return changed


def patch_schema_sql(root, dry_run):
    p = root / "supabase" / "schema.sql"
    if not p.exists():
        return False
    src = p.read_text(encoding="utf-8")
    if "CREATE TABLE IF NOT EXISTS page_views" in src:
        print("  [SKIP] supabase/schema.sql: tables Batch 11 déjà présentes")
        return False
    block = """
-- === BATCH 11 ADMIN & ANALYTICS ===
CREATE TABLE IF NOT EXISTS page_views (
  id BIGSERIAL PRIMARY KEY,
  day TEXT NOT NULL,
  path TEXT NOT NULL,
  course_id BIGINT REFERENCES courses(id) ON DELETE SET NULL,
  visitor_hash TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS i_pv_day_path ON page_views(day, path);
CREATE INDEX IF NOT EXISTS i_pv_course_day ON page_views(course_id, day);
ALTER TABLE enrollments ADD COLUMN IF NOT EXISTS reject_reason TEXT DEFAULT '';
"""
    src = src.rstrip() + "\n" + block
    print("  [OK]   supabase/schema.sql: ajout page_views + reject_reason")
    if not dry_run:
        p.write_text(src, encoding="utf-8")
    return True


def patch_app_js(root, dry_run):
    p = root / "public" / "app.js"
    src = p.read_text(encoding="utf-8")
    changed = False

    if APP_MARKER in src:
        print("  [SKIP] app.js: tracking visiteurs déjà ajouté")
        return False

    old_route = "  const { path, query } = parseHash();"
    new_route = """  const { path, query } = parseHash();
  trackPageView(path);"""
    src, c = replace_once_or_note(src, old_route, new_route, "app.js: appel trackPageView(path) dans route()", "trackPageView(path);")
    changed = changed or c

    helper = """
/* === BATCH 11 TRACKING === */
let _lastTracked = '';
function trackPageView(path) {
  if (!path || /^\\/(admin|formateur|apprendre)\\b/i.test(path)) return;
  if (_lastTracked === path) return;
  _lastTracked = path;
  try {
    fetch('/api/track', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ path }),
      keepalive: true,
    }).catch(() => {});
  } catch (_) {}
}
"""
    src = src.rstrip() + "\n" + helper
    print("  [OK]   app.js: ajout fonction trackPageView()")
    changed = True

    if changed and not dry_run:
        p.write_text(src, encoding="utf-8")
    return changed


DASH_HELPERS = """
/* === BATCH 11 ADMIN ENHANCEMENTS === */
function downloadCSV(filename, headers, rows) {
  const escCsv = v => '"' + String(v ?? '').replace(/"/g, '""').replace(/\\r?\\n/g, ' ') + '"';
  const lines = [headers.map(escCsv).join(';'), ...rows.map(r => r.map(escCsv).join(';'))];
  const blob = new Blob(['\\uFEFF' + lines.join('\\r\\n')], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url; a.download = filename;
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

function modalPrompt(title, label, initial, onOk, placeholder = '') {
  modal(`<h3>${esc(title)}</h3><form id="mpf"><label style="margin-top:0">${esc(label)}</label><textarea name="val" placeholder="${esc(placeholder)}" required maxlength="300">${esc(initial || '')}</textarea><div class="row spread mt"><button type="button" class="btn ghost" onclick="closeModal()">Annuler</button><button class="btn">Valider</button></div></form>`);
  $('#mpf').onsubmit = e => {
    e.preventDefault();
    const v = e.target.val.value.trim();
    if (!v) return;
    closeModal();
    onOk(v);
  };
}

on(/^\\/admin\\/discussions$/, async (_, qy) => {
  if (!need('admin')) return;
  const qs = qy.q ? '?q=' + encodeURIComponent(qy.q) : '';
  const [{ discussions }, { b }] = await Promise.all([api('/admin/discussions' + qs), adminBadges()]);
  dashLayout('admin', 'discussions', `<h1>Discussions Q&amp;R</h1>
    <p class="muted">Vue centralisée des dernières questions et réponses dans toutes les formations.</p>
    <form class="row mb" id="df"><input name="q" placeholder="Rechercher un message, auteur ou cours…" value="${esc(qy.q || '')}" style="max-width:320px"><button class="btn ghost">Filtrer</button></form>
    ${discussions.length ? `<div class="card tablewrap"><table><tr><th>Date</th><th>Formation</th><th>Auteur</th><th>Message</th><th></th></tr>${discussions.map(d => `<tr><td class="small">${fdate(d.created_at)}</td><td><a href="#/apprendre/${d.course_id}/discussions"><b>${esc(d.course_title)}</b></a></td><td>${esc(d.author_name)}<div class="small muted">${esc(d.author_role)}</div></td><td style="max-width:360px;white-space:pre-wrap">${d.parent_id ? '<span class="badge gold" style="margin-right:6px">Réponse</span>' : ''}${esc(d.body)}</td><td><button class="btn sm red" data-adel="${d.id}">Supprimer</button></td></tr>`).join('')}</table></div>` : '<div class="card empty">Aucune discussion pour le moment.</div>'}`, b);
  $('#df').onsubmit = e => { e.preventDefault(); const v = e.target.q.value.trim(); go('#/admin/discussions' + (v ? '?q=' + encodeURIComponent(v) : '')); };
  $$('[data-adel]').forEach(btn => btn.onclick = () => {
    modal(`<h3>Supprimer ce message ?</h3><p class="muted">Cette action est définitive (et supprime aussi ses réponses éventuelles).</p><div class="row spread mt"><button class="btn ghost" onclick="closeModal()">Annuler</button><button class="btn red" id="okdel">Supprimer</button></div>`);
    $('#okdel').onclick = async () => {
      closeModal();
      try { await api('/discussions/' + btn.dataset.adel, { method: 'DELETE' }); toast('Message supprimé', 'ok'); route(); }
      catch (x) { toast(x.message, 'err'); }
    };
  });
});
"""


def patch_dash_js(root, dry_run):
    p = root / "public" / "dash.js"
    src = p.read_text(encoding="utf-8")
    changed = False

    # 1) Menu admin : ajouter Discussions
    old_nav = "['messages', 'chat', 'Messages'], ['categories', 'folder', 'Catégories']"
    new_nav = "['messages', 'chat', 'Messages'], ['discussions', 'book', 'Discussions'], ['categories', 'folder', 'Catégories']"
    src, c = replace_once_or_note(src, old_nav, new_nav, "dash.js: lien Discussions dans le menu admin", "['discussions', 'book', 'Discussions']")
    changed = changed or c

    # 2) Analytics visiteurs dans #/admin
    old_dash = """  const { s, b } = await adminBadges();
  const max = Math.max(1, ...s.days.map(d => d.n));
  dashLayout('admin', '', `<h1>Tableau de bord</h1>
    ${s.pending_courses + s.pending_payments + s.pending_instructors ? `<div class="warn"><b>À traiter :</b> ${s.pending_courses} formation(s) à valider · ${s.pending_payments} paiement(s) · ${s.pending_instructors} formateur(s) à approuver</div>` : ''}
    <div class="kpis">${kpi((s.users.apprenant || 0), 'Apprenants')}${kpi((s.users.formateur || 0), 'Formateurs')}${kpi(s.courses.publie || 0, 'Formations publiées')}${kpi(s.enrollments, 'Inscriptions')}${kpi(s.certificates, 'Certificats délivrés')}</div>
    <div class="kpis">${kpi(num(s.gross) + ' FCFA', 'Ventes totales')}${kpi(num(s.platform) + ' FCFA', 'Commission plateforme', 'gold')}${kpi(num(s.instructors_share) + ' FCFA', 'Part des formateurs')}</div>
    <div class="card chartbox mb"><h3>Inscriptions des 14 derniers jours</h3>${barChart(s.days)}</div>
    <div class="card pad"><h3>Formations les plus suivies</h3>${s.top.length ? `<table>${s.top.map(c => `<tr><td><a href="#/cours/${c.id}">${esc(c.title)}</a></td><td>${esc(c.instructor_name)}</td><td>${c.students} apprenant(s)</td></tr>`).join('')}</table>` : '<p class="muted">Aucune formation publiée.</p>'}</div>`, b);"""
    new_dash = """  const [{ s, b }, an] = await Promise.all([adminBadges(), api('/admin/analytics').catch(() => ({ today: 0, last7: 0, last30: 0, views30: 0, enrollments30: 0, conversion30: 0, days: [], top_viewed: [] }))]);
  dashLayout('admin', '', `<h1>Tableau de bord</h1>
    ${s.pending_courses + s.pending_payments + s.pending_instructors ? `<div class="warn"><b>À traiter :</b> ${s.pending_courses} formation(s) à valider · ${s.pending_payments} paiement(s) · ${s.pending_instructors} formateur(s) à approuver</div>` : ''}
    <div class="kpis">${kpi(an.today || 0, 'Visiteurs aujourd\\'hui', 'gold')}${kpi(an.last7 || 0, 'Visiteurs (7 j)')}${kpi(an.last30 || 0, 'Visiteurs (30 j)')}${kpi(an.views30 || 0, 'Pages vues (30 j)')}${kpi((an.conversion30 || 0) + ' %', 'Conversion (30 j)')}</div>
    <div class="kpis">${kpi((s.users.apprenant || 0), 'Apprenants')}${kpi((s.users.formateur || 0), 'Formateurs')}${kpi(s.courses.publie || 0, 'Formations publiées')}${kpi(s.enrollments, 'Inscriptions')}${kpi(s.certificates, 'Certificats délivrés')}</div>
    <div class="kpis">${kpi(num(s.gross) + ' FCFA', 'Ventes totales')}${kpi(num(s.platform) + ' FCFA', 'Commission plateforme', 'gold')}${kpi(num(s.instructors_share) + ' FCFA', 'Part des formateurs')}</div>
    <div class="card chartbox mb"><h3>Visiteurs uniques des 14 derniers jours</h3>${barChart(an.days || [])}</div>
    <div class="card chartbox mb"><h3>Inscriptions des 14 derniers jours</h3>${barChart(s.days)}</div>
    <div class="card pad mb"><h3>Formations les plus consultées (30 j)</h3>${(an.top_viewed || []).length ? `<table><tr><th>Formation</th><th>Visiteurs</th><th>Pages vues</th><th>Inscriptions</th></tr>${an.top_viewed.map(c => `<tr><td><a href="#/cours/${c.id}">${esc(c.title)}</a></td><td><b>${c.visitors || 0}</b></td><td>${c.views || 0}</td><td>${c.students || 0}</td></tr>`).join('')}</table>` : '<p class="muted">Aucune visite enregistrée pour le moment.</p>'}</div>
    <div class="card pad"><h3>Formations les plus suivies</h3>${s.top.length ? `<table>${s.top.map(c => `<tr><td><a href="#/cours/${c.id}">${esc(c.title)}</a></td><td>${esc(c.instructor_name)}</td><td>${c.students} apprenant(s)</td></tr>`).join('')}</table>` : '<p class="muted">Aucune formation publiée.</p>'}</div>`, b);"""
    src, c = replace_once_or_note(src, old_dash, new_dash, "dash.js: KPIs & graphe visiteurs dans #/admin", "/admin/analytics")
    changed = changed or c

    # 3) Modale refus cours (remplace prompt())
    old_c_ref = "if (decision === 'refuser') { note = prompt('Motif du refus (visible par le formateur) :') || ''; if (!note) return; }"
    new_c_ref = "if (decision === 'refuser') { return modalPrompt('Refuser la formation', 'Motif du refus (visible par le formateur)', '', async n => { try { await api(`/admin/courses/${id}/decision`, { method: 'POST', body: { decision, note: n } }); toast('Formation refusée', 'ok'); route(); } catch (x) { toast(x.message, 'err'); } }, 'Ex. : audio trop faible sur la leçon 2'); }"
    src, c = replace_once_or_note(src, old_c_ref, new_c_ref, "dash.js: modale motif de refus sur #/admin/cours", "Refuser la formation")
    changed = changed or c

    # 4) Motif refus paiement + bouton Export CSV paiements
    old_p_hdr = "<h1>Paiements et inscriptions</h1>"
    new_p_hdr = '<div class="row spread mb"><h1 style="margin:0">Paiements et inscriptions</h1><button class="btn ghost sm" id="csv-pay">Exporter CSV</button></div>'
    src, c = replace_once_or_note(src, old_p_hdr, new_p_hdr, "dash.js: bouton Export CSV sur #/admin/paiements", 'id="csv-pay"')
    changed = changed or c

    old_p_btn = "$$('[data-p]').forEach(btn => btn.onclick = async () => { const [decision, id] = btn.dataset.p.split(':'); try { await api(`/admin/payments/${id}/decision`, { method: 'POST', body: { decision } }); toast('Mis à jour', 'ok'); route(); } catch (x) { toast(x.message, 'err'); } });"
    new_p_btn = """const _cp = $('#csv-pay');
  if (_cp) _cp.onclick = () => downloadCSV('paiements-savoir-faso.csv', ['Date', 'Apprenant', 'Telephone', 'Formation', 'Montant FCFA', 'Methode', 'Reference', 'Statut', 'Motif refus'], payments.map(p => [fdate(p.created_at), p.learner, p.phone || '', p.title, p.amount || 0, METHODS[p.method] || p.method, p.reference || '', p.status, p.reject_reason || '']));
  $$('[data-p]').forEach(btn => btn.onclick = async () => {
    const [decision, id] = btn.dataset.p.split(':');
    if (decision === 'refuse') {
      return modalPrompt('Refuser le paiement', 'Motif du refus (visible pour le suivi)', '', async note => {
        try { await api(`/admin/payments/${id}/decision`, { method: 'POST', body: { decision, note } }); toast('Paiement refusé', 'ok'); route(); }
        catch (x) { toast(x.message, 'err'); }
      }, 'Ex. : référence SMS introuvable ou montant incomplet');
    }
    try { await api(`/admin/payments/${id}/decision`, { method: 'POST', body: { decision } }); toast('Mis à jour', 'ok'); route(); } catch (x) { toast(x.message, 'err'); }
  });"""
    src, c = replace_once_or_note(src, old_p_btn, new_p_btn, "dash.js: export CSV + modale motif refus paiement", "downloadCSV('paiements-savoir-faso.csv'")
    changed = changed or c

    # 5) Export CSV utilisateurs
    old_u_hdr = '<button class="btn" id="nu">${ico(\'plus\', 17)}Nouvel utilisateur</button>'
    new_u_hdr = '<div class="row" style="gap:8px"><button class="btn ghost sm" id="csv-usr">Exporter CSV</button><button class="btn" id="nu">${ico(\'plus\', 17)}Nouvel utilisateur</button></div>'
    src, c = replace_once_or_note(src, old_u_hdr, new_u_hdr, "dash.js: bouton Export CSV sur #/admin/utilisateurs", 'id="csv-usr"')
    changed = changed or c

    old_u_end = "  $('#uf').onsubmit = e => {"
    new_u_end = """  const _cu = $('#csv-usr');
  if (_cu) _cu.onclick = () => downloadCSV('utilisateurs-savoir-faso.csv', ['Nom', 'Email', 'Telephone', 'Role', 'Statut', 'Inscription'], users.map(u => [u.name, u.email, u.phone || '', u.role, u.status, fdate(u.created_at)]));
  $('#uf').onsubmit = e => {"""
    src, c = replace_once_or_note(src, old_u_end, new_u_end, "dash.js: handler Export CSV utilisateurs", "downloadCSV('utilisateurs-savoir-faso.csv'")
    changed = changed or c

    # 6) Export CSV reversements
    old_r_hdr = "<h1>Reversements aux formateurs</h1>"
    new_r_hdr = '<div class="row spread mb"><h1 style="margin:0">Reversements aux formateurs</h1><button class="btn ghost sm" id="csv-rev">Exporter CSV</button></div>'
    src, c = replace_once_or_note(src, old_r_hdr, new_r_hdr, "dash.js: bouton Export CSV sur #/admin/reversements", 'id="csv-rev"')
    changed = changed or c

    old_r_btn = "  $$('[data-r]').forEach(btn => btn.onclick = () => {"
    new_r_btn = """  const _cr = $('#csv-rev');
  if (_cr) _cr.onclick = () => downloadCSV('reversements-savoir-faso.csv', ['Date', 'Formateur', 'Montant FCFA', 'Note'], (d.history || []).map(h => [fdate(h.created_at), h.name, h.amount || 0, h.note || '']));
  $$('[data-r]').forEach(btn => btn.onclick = () => {"""
    src, c = replace_once_or_note(src, old_r_btn, new_r_btn, "dash.js: handler Export CSV reversements", "downloadCSV('reversements-savoir-faso.csv'")
    changed = changed or c

    # 7) Édition complète catégorie (nom + icône via modal())
    old_cat_edit = """  $$('[data-e]').forEach(btn => btn.onclick = () => { const c = cfg.categories.find(k => k.id === +btn.dataset.e); const name = prompt('Nom de la catégorie :', c.name); if (!name) return; const icon = catIcon(c); api('/admin/categories/' + c.id, { method: 'PUT', body: { name, icon } }).then(() => route()).catch(x => toast(x.message, 'err')); });"""
    new_cat_edit = """  $$('[data-e]').forEach(btn => btn.onclick = () => {
    const c = cfg.categories.find(k => k.id === +btn.dataset.e); if (!c) return;
    modal(`<h3>Modifier la catégorie</h3><form id="cef"><label style="margin-top:0">Nom</label><input name="name" value="${esc(c.name)}" required><label>Icône</label><select name="icon">${ICON_CHOICES.map(([k, t]) => `<option value="${k}" ${catIcon(c) === k ? 'selected' : ''}>${t}</option>`).join('')}</select><div class="row spread mt"><button type="button" class="btn ghost" onclick="closeModal()">Annuler</button><button class="btn">Enregistrer</button></div></form>`);
    $('#cef').onsubmit = e => { e.preventDefault(); api('/admin/categories/' + c.id, { method: 'PUT', body: Object.fromEntries(new FormData(e.target)) }).then(() => { closeModal(); toast('Catégorie mise à jour', 'ok'); route(); }).catch(x => toast(x.message, 'err')); };
  });"""
    src, c = replace_once_or_note(src, old_cat_edit, new_cat_edit, "dash.js: modale édition catégorie (nom + icône)", "Modifier la catégorie")
    changed = changed or c

    # 8) Helpers & vue #/admin/discussions
    if DASH_MARKER in src:
        print("  [SKIP] dash.js: helpers CSV/modale & vue #/admin/discussions déjà ajoutés")
    else:
        src = src.rstrip() + "\n" + DASH_HELPERS
        print("  [OK]   dash.js: ajout helpers downloadCSV/modalPrompt & vue #/admin/discussions")
        changed = True

    if changed and not dry_run:
        p.write_text(src, encoding="utf-8")
    return changed


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--root", default=".")
    args = parser.parse_args()
    root = pathlib.Path(args.root).resolve()

    print(f"Application Batch 11 (Admin + Analytics visiteurs) sur {root} (dry_run={args.dry_run})")
    results = [
        patch_server_py(root, args.dry_run),
        patch_schema_sql(root, args.dry_run),
        patch_app_js(root, args.dry_run),
        patch_dash_js(root, args.dry_run),
    ]
    print(f"Terminé — {sum(results)} fichier(s) modifié(s).")


if __name__ == "__main__":
    main()
