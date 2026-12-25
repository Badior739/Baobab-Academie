#!/usr/bin/env python3
"""Patch chirurgical Batch 8 : Administration CRUD complète + onglets Avis & Certificats.
Sûr à exécuter plusieurs fois (idempotent).
Usage : python3 apply_batch8_admin_crud.py [--dry-run] [--root .]
"""
import argparse
import pathlib


SERVER_MARKER = "# === BATCH 8 ADMIN CRUD ==="
DASH_MARKER = "/* === BATCH 8 ADMIN CRUD UI === */"


def replace_once_or_note(content, old, new, label, already_marker=None):
    if already_marker and already_marker in content:
        print(f"  [SKIP] {label} (déjà appliqué)")
        return content, False
    if old in content:
        print(f"  [OK]   {label}")
        return content.replace(old, new, 1), True
    print(f"  [WARN] {label} (motif introuvable — vérifie manuellement)")
    return content, False


SERVER_NEW_ROUTES = """
# === BATCH 8 ADMIN CRUD ===
@route("DELETE", r"/api/admin/users/(\\d+)", "admin")
def api_a_user_del(ctx, uid):
    uid = int(uid)
    u = q1("SELECT id,role FROM users WHERE id=?", (uid,))
    if not u:
        bad("Utilisateur introuvable", 404)
    if u["id"] == ctx.user["id"]:
        bad("Vous ne pouvez pas supprimer votre propre compte administrateur")
    if q1("SELECT 1 FROM courses WHERE instructor_id=?", (uid,)):
        bad("Impossible : ce compte possède encore des formations. Réaffectez-les ou supprimez-les d'abord.")
    ex("DELETE FROM users WHERE id=?", (uid,))
    return {"ok": True}


@route("DELETE", r"/api/admin/courses/(\\d+)", "admin")
def api_a_course_del(ctx, cid):
    cid = int(cid)
    c = q1("SELECT id FROM courses WHERE id=?", (cid,))
    if not c:
        bad("Formation introuvable", 404)
    force = ctx.query.get("force") == "1"
    if not force and q1("SELECT 1 FROM enrollments WHERE course_id=? AND status='valide'", (cid,)):
        bad("Des apprenants sont inscrits à cette formation. Dépubliez-la ou utilisez la suppression forcée.")
    ex("DELETE FROM courses WHERE id=?", (cid,))
    return {"ok": True}


@route("DELETE", r"/api/admin/payments/(\\d+)", "admin")
def api_a_pay_del(ctx, eid):
    eid = int(eid)
    e = q1("SELECT id FROM enrollments WHERE id=?", (eid,))
    if not e:
        bad("Paiement introuvable", 404)
    ex("DELETE FROM enrollments WHERE id=?", (eid,))
    return {"ok": True}


@route("DELETE", r"/api/admin/payouts/(\\d+)", "admin")
def api_a_payout_del(ctx, pid):
    pid = int(pid)
    p = q1("SELECT id FROM payouts WHERE id=?", (pid,))
    if not p:
        bad("Reversement introuvable", 404)
    ex("DELETE FROM payouts WHERE id=?", (pid,))
    return {"ok": True}


@route("GET", "/api/admin/reviews", "admin")
def api_a_reviews(ctx):
    return {"reviews": q(
        "SELECT r.user_id, r.course_id, r.rating, r.comment, r.created_at, "
        "u.name AS learner, c.title AS course_title "
        "FROM reviews r JOIN users u ON u.id=r.user_id JOIN courses c ON c.id=r.course_id "
        "ORDER BY r.created_at DESC LIMIT 300"
    )}


@route("DELETE", r"/api/admin/reviews/(\\d+)/(\\d+)", "admin")
def api_a_review_del(ctx, uid, cid):
    ex("DELETE FROM reviews WHERE user_id=? AND course_id=?", (int(uid), int(cid)))
    return {"ok": True}


@route("GET", "/api/admin/certificates", "admin")
def api_a_certs(ctx):
    return {"certificates": q(
        "SELECT ct.code, ct.created_at, u.name AS learner, u.email, c.title AS course_title, c.id AS course_id "
        "FROM certificates ct JOIN users u ON u.id=ct.user_id JOIN courses c ON c.id=ct.course_id "
        "ORDER BY ct.created_at DESC LIMIT 300"
    )}


@route("DELETE", r"/api/admin/certificates/([A-Za-z0-9-]+)", "admin")
def api_a_cert_del(ctx, code):
    c = q1("SELECT code FROM certificates WHERE UPPER(code)=UPPER(?)", (code,))
    if not c:
        bad("Certificat introuvable", 404)
    ex("DELETE FROM certificates WHERE code=?", (c["code"],))
    return {"ok": True}
"""


def patch_server_py(root, dry_run):
    p = root / "server.py"
    src = p.read_text(encoding="utf-8")
    changed = False

    # 1) Étendre PUT /api/admin/users/:id (nom, email, téléphone, mot de passe optionnel)
    old_user_upd = (
        'def api_a_user_upd(ctx, uid):\n'
        '    u = q1("SELECT * FROM users WHERE id=?", (int(uid),))\n'
        '    if not u:\n'
        '        bad("Utilisateur introuvable", 404)\n'
        '    role, status = ctx.s("role", u["role"]), ctx.s("status", u["status"])\n'
        '    if role not in ("apprenant", "formateur", "admin") or status not in ("actif", "suspendu", "en_attente"):\n'
        '        bad("Valeur invalide")\n'
        '    if u["id"] == ctx.user["id"] and (role != "admin" or status != "actif"):\n'
        '        bad("Vous ne pouvez pas modifier votre propre accès administrateur")\n'
        '    ex("UPDATE users SET role=?,status=? WHERE id=?", (role, status, u["id"]))\n'
        '    if status == "suspendu":\n'
        '        ex("DELETE FROM sessions WHERE user_id=?", (u["id"],))\n'
        '    return {"ok": True}'
    )
    new_user_upd = (
        'def api_a_user_upd(ctx, uid):\n'
        '    u = q1("SELECT * FROM users WHERE id=?", (int(uid),))\n'
        '    if not u:\n'
        '        bad("Utilisateur introuvable", 404)\n'
        '    role, status = ctx.s("role", u["role"]), ctx.s("status", u["status"])\n'
        '    name = ctx.s("name", u["name"], maxlen=100) or u["name"]\n'
        '    email = (ctx.s("email", u["email"], maxlen=150) or u["email"]).lower()\n'
        '    phone = ctx.s("phone", u["phone"] or "", maxlen=30)\n'
        '    new_pw = ctx.s("password", "", maxlen=200)\n'
        '    if role not in ("apprenant", "formateur", "admin") or status not in ("actif", "suspendu", "en_attente"):\n'
        '        bad("Valeur invalide")\n'
        '    if not EMAIL_RE.match(email):\n'
        '        bad("Adresse e-mail invalide")\n'
        '    if email != u["email"].lower() and q1("SELECT 1 FROM users WHERE LOWER(email)=LOWER(?) AND id<>?", (email, u["id"])):\n'
        '        bad("Cette adresse e-mail est déjà utilisée", 409)\n'
        '    if u["id"] == ctx.user["id"] and (role != "admin" or status != "actif"):\n'
        '        bad("Vous ne pouvez pas modifier votre propre accès administrateur")\n'
        '    if new_pw:\n'
        '        if len(new_pw) < 6:\n'
        '            bad("Le mot de passe doit contenir au moins 6 caractères")\n'
        '        h, salt = hash_pw(new_pw)\n'
        '        ex("UPDATE users SET name=?,email=?,phone=?,role=?,status=?,pw_hash=?,pw_salt=? WHERE id=?",\n'
        '           (name, email, phone, role, status, h, salt, u["id"]))\n'
        '    else:\n'
        '        ex("UPDATE users SET name=?,email=?,phone=?,role=?,status=? WHERE id=?",\n'
        '           (name, email, phone, role, status, u["id"]))\n'
        '    if status == "suspendu":\n'
        '        ex("DELETE FROM sessions WHERE user_id=?", (u["id"],))\n'
        '    return {"ok": True}'
    )
    src, c = replace_once_or_note(
        src,
        old_user_upd,
        new_user_upd,
        "server.py: PUT /api/admin/users/:id étendu (nom, email, téléphone, mot de passe optionnel)",
        "new_pw = ctx.s(\"password\"",
    )
    changed = changed or c

    # 2) Ajouter p.id dans l'historique des reversements
    old_payout_hist = '"history": q("SELECT p.amount,p.note,p.created_at,u.name FROM payouts p JOIN users u ON u.id=p.instructor_id ORDER BY p.id DESC LIMIT 50")'
    new_payout_hist = '"history": q("SELECT p.id,p.amount,p.note,p.created_at,u.name FROM payouts p JOIN users u ON u.id=p.instructor_id ORDER BY p.id DESC LIMIT 50")'
    src, c = replace_once_or_note(
        src,
        old_payout_hist,
        new_payout_hist,
        "server.py: ajout p.id dans GET /api/admin/payouts",
        "SELECT p.id,p.amount,p.note",
    )
    changed = changed or c

    # 3) Ajouter recherche optionnelle dans GET /api/admin/payments
    old_pay_sql = (
        'def api_a_payments(ctx):\n'
        '    where, args = "", ()\n'
        '    if ctx.query.get("status"):\n'
        '        where, args = " WHERE e.status=?", (ctx.query["status"],)'
    )
    new_pay_sql = (
        'def api_a_payments(ctx):\n'
        '    conds, args = [], []\n'
        '    if ctx.query.get("status"):\n'
        '        conds.append("e.status=?")\n'
        '        args.append(ctx.query["status"])\n'
        '    qs = ctx.query.get("q", "").strip()\n'
        '    if qs:\n'
        '        conds.append("(LOWER(u.name) LIKE LOWER(?) OR LOWER(e.reference) LIKE LOWER(?) OR LOWER(c.title) LIKE LOWER(?))")\n'
        '        args += [f"%{qs}%"] * 3\n'
        '    where = (" WHERE " + " AND ".join(conds)) if conds else ""'
    )
    src, c = replace_once_or_note(
        src,
        old_pay_sql,
        new_pay_sql,
        "server.py: recherche par nom/référence/formation dans GET /api/admin/payments",
        "LOWER(e.reference) LIKE LOWER(?)",
    )
    changed = changed or c

    # 4) Ajouter les nouvelles routes DELETE + GET/DELETE avis & certificats
    if SERVER_MARKER in src:
        print("  [SKIP] server.py: routes Batch 8 déjà ajoutées")
    else:
        anchor = "# ---------------------------------------------------------------- données de démonstration"
        if anchor in src:
            src = src.replace(anchor, SERVER_NEW_ROUTES + "\n\n" + anchor, 1)
            print("  [OK]   server.py: ajout routes DELETE (users/courses/payments/payouts) + Avis + Certificats")
            changed = True
        else:
            print("  [WARN] server.py: ancre 'données de démonstration' introuvable")

    if changed and not dry_run:
        p.write_text(src, encoding="utf-8")
    return changed


DASH_NEW_ROUTES = """
/* === BATCH 8 ADMIN CRUD UI === */
on(/^\\/admin\\/avis$/, async () => {
  if (!need('admin')) return;
  const [{ reviews }, { b }] = await Promise.all([api('/admin/reviews'), adminBadges()]);
  dashLayout('admin', 'avis', `<h1>Modération des avis</h1>
    <p class="muted">Supprimez les avis de test, doublons ou contenus inappropriés.</p>
    ${reviews.length ? `<div class="card tablewrap"><table><tr><th>Date</th><th>Formation</th><th>Apprenant</th><th>Note</th><th>Commentaire</th><th></th></tr>${reviews.map(r => `<tr><td class="small">${fdate(r.created_at)}</td><td><a href="#/cours/${r.course_id}"><b>${esc(r.course_title)}</b></a></td><td>${esc(r.learner)}</td><td>${r.rating} ★</td><td>${esc(r.comment || '')}</td><td><button class="btn sm red" data-delr="${r.user_id}:${r.course_id}">Supprimer</button></td></tr>`).join('')}</table></div>` : '<div class="card empty">Aucun avis publié.</div>'}`, b);
  $$('[data-delr]').forEach(btn => btn.onclick = async () => {
    const [uid, cid] = btn.dataset.delr.split(':');
    if (!confirm('Supprimer définitivement cet avis ?')) return;
    try { await api(`/admin/reviews/${uid}/${cid}`, { method: 'DELETE' }); toast('Avis supprimé', 'ok'); route(); } catch (x) { toast(x.message, 'err'); }
  });
});

on(/^\\/admin\\/certificats$/, async () => {
  if (!need('admin')) return;
  const [{ certificates }, { b }] = await Promise.all([api('/admin/certificates'), adminBadges()]);
  dashLayout('admin', 'certificats', `<h1>Certificats délivrés</h1>
    <p class="muted">Consultez, vérifiez ou révoquez les certificats émis.</p>
    ${certificates.length ? `<div class="card tablewrap"><table><tr><th>Code</th><th>Apprenant</th><th>Formation</th><th>Date</th><th></th></tr>${certificates.map(c => `<tr><td><a href="#/verifier/${encodeURIComponent(c.code)}"><b>${esc(c.code)}</b></a></td><td>${esc(c.learner)}<div class="small muted">${esc(c.email)}</div></td><td><a href="#/cours/${c.course_id}">${esc(c.course_title)}</a></td><td class="small">${fdate(c.created_at)}</td><td><button class="btn sm red" data-delc="${esc(c.code)}">Révoquer</button></td></tr>`).join('')}</table></div>` : '<div class="card empty">Aucun certificat délivré.</div>'}`, b);
  $$('[data-delc]').forEach(btn => btn.onclick = async () => {
    const code = btn.dataset.delc;
    if (!confirm(`Révoquer définitivement le certificat ${code} ?`)) return;
    try { await api('/admin/certificates/' + encodeURIComponent(code), { method: 'DELETE' }); toast('Certificat révoqué', 'ok'); route(); } catch (x) { toast(x.message, 'err'); }
  });
});
"""


def patch_dash_js(root, dry_run):
    p = root / "public" / "dash.js"
    src = p.read_text(encoding="utf-8")
    changed = False

    # 1) Menu latéral admin : ajouter Avis & Certificats
    old_nav = "['utilisateurs', 'users', 'Utilisateurs', badges.instructors], ['categories', 'folder', 'Catégories'], ['reversements', 'cash', 'Reversements'], ['parametres', 'gear', 'Paramètres']"
    new_nav = "['utilisateurs', 'users', 'Utilisateurs', badges.instructors], ['avis', 'star', 'Avis'], ['certificats', 'award', 'Certificats'], ['categories', 'folder', 'Catégories'], ['reversements', 'cash', 'Reversements'], ['parametres', 'gear', 'Paramètres']"
    src, c = replace_once_or_note(src, old_nav, new_nav, "dash.js: menu admin enrichi (Avis, Certificats)", "['avis', 'star', 'Avis']")
    changed = changed or c

    # 2) Formations : bouton Éditer + Supprimer
    old_course_actions = """<td><div class="row" style="gap:6px">${c.status !== 'publie' ? `<button class="btn sm" data-d="publier:${c.id}">Publier</button>` : `<button class="btn sm ghost" data-d="depublier:${c.id}">Dépublier</button>`}${c.status === 'en_attente' ? `<button class="btn sm red" data-d="refuser:${c.id}">Refuser</button>` : ''}</div></td></tr>`).join('')}</table></div>` : '<div class="card empty">Aucune formation dans cette catégorie.</div>'}`, b);
  $$('[data-d]').forEach(btn => btn.onclick = async () => {
    const [decision, id] = btn.dataset.d.split(':'); let note = '';
    if (decision === 'refuser') { note = prompt('Motif du refus (visible par le formateur) :') || ''; if (!note) return; }
    try { await api(`/admin/courses/${id}/decision`, { method: 'POST', body: { decision, note } }); toast('Mis à jour', 'ok'); route(); } catch (x) { toast(x.message, 'err'); }
  });"""
    new_course_actions = """<td><div class="row" style="gap:6px;flex-wrap:wrap"><a class="btn sm ghost" href="#/formateur/cours/${c.id}">Éditer</a>${c.status !== 'publie' ? `<button class="btn sm" data-d="publier:${c.id}">Publier</button>` : `<button class="btn sm ghost" data-d="depublier:${c.id}">Dépublier</button>`}${c.status === 'en_attente' ? `<button class="btn sm red" data-d="refuser:${c.id}">Refuser</button>` : ''}<button class="btn sm red" data-cdel="${c.id}">Supprimer</button></div></td></tr>`).join('')}</table></div>` : '<div class="card empty">Aucune formation dans cette catégorie.</div>'}`, b);
  $$('[data-d]').forEach(btn => btn.onclick = async () => {
    const [decision, id] = btn.dataset.d.split(':'); let note = '';
    if (decision === 'refuser') { note = prompt('Motif du refus (visible par le formateur) :') || ''; if (!note) return; }
    try { await api(`/admin/courses/${id}/decision`, { method: 'POST', body: { decision, note } }); toast('Mis à jour', 'ok'); route(); } catch (x) { toast(x.message, 'err'); }
  });
  $$('[data-cdel]').forEach(btn => btn.onclick = async () => {
    const id = btn.dataset.cdel;
    if (!confirm('Supprimer définitivement cette formation et son programme ?')) return;
    try { await api('/admin/courses/' + id, { method: 'DELETE' }); toast('Formation supprimée', 'ok'); route(); } catch (x) { toast(x.message, 'err'); }
  });"""
    src, c = replace_once_or_note(src, old_course_actions, new_course_actions, "dash.js: boutons Éditer et Supprimer sur #/admin/cours", "data-cdel")
    changed = changed or c

    # 3) Paiements : recherche + bouton Supprimer
    old_pay_route = (
        "const [{ payments }, { b }] = await Promise.all([api('/admin/payments' + (qy.status ? '?status=' + qy.status : '')), adminBadges()]);\n"
        "  dashLayout('admin', 'paiements', `<h1>Paiements et inscriptions</h1>\n"
        "    ${S.cfg.settings.mode_test === '1' ? '<div class=\"warn\">Le <b>mode test</b> est actif : les inscriptions payantes sont validées automatiquement. Désactivez-le dans Paramètres pour contrôler les paiements Mobile Money.</div>' : ''}\n"
        "    <div class=\"row mb\">${[['', 'Tous'], ['en_attente', 'À vérifier'], ['valide', 'Validés'], ['refuse', 'Refusés']].map(([k, t]) => `<a class=\"btn sm ${(qy.status || '') === k ? '' : 'ghost'}\" href=\"#/admin/paiements${k ? '?status=' + k : ''}\">${t}</a>`).join('')}</div>\n"
        "    ${payments.length ? `<div class=\"card tablewrap\"><table><tr><th>Date</th><th>Apprenant</th><th>Formation</th><th>Montant</th><th>Moyen / réf.</th><th>Statut</th><th></th></tr>${payments.map(p => `<tr><td class=\"small\">${fdate(p.created_at)}</td><td>${esc(p.learner)}<div class=\"small muted\">${esc(p.phone || '')}</div></td><td>${esc(p.title)}</td><td><b>${p.amount ? num(p.amount) + ' FCFA' : 'Gratuit'}</b></td><td>${esc(METHODS[p.method] || p.method)}<div class=\"small muted\">${esc(p.reference)}</div></td><td>${badge(p.status)}</td>\n"
        "      <td>${p.status === 'en_attente' ? `<div class=\"row\" style=\"gap:6px;flex-wrap:nowrap\"><button class=\"btn sm\" data-p=\"valide:${p.id}\">Valider</button><button class=\"btn sm red\" data-p=\"refuse:${p.id}\">Refuser</button></div>` : ''}</td></tr>`).join('')}</table></div>` : '<div class=\"card empty\">Aucun paiement.</div>'}`, b);\n"
        "  $$('[data-p]').forEach(btn => btn.onclick = async () => { const [decision, id] = btn.dataset.p.split(':'); try { await api(`/admin/payments/${id}/decision`, { method: 'POST', body: { decision } }); toast('Mis à jour', 'ok'); route(); } catch (x) { toast(x.message, 'err'); } });"
    )
    new_pay_route = (
        "const pq = new URLSearchParams(); if (qy.status) pq.set('status', qy.status); if (qy.q) pq.set('q', qy.q);\n"
        "  const [{ payments }, { b }] = await Promise.all([api('/admin/payments' + (pq.toString() ? '?' + pq : '')), adminBadges()]);\n"
        "  dashLayout('admin', 'paiements', `<h1>Paiements et inscriptions</h1>\n"
        "    ${S.cfg.settings.mode_test === '1' ? '<div class=\"warn\">Le <b>mode test</b> est actif : les inscriptions payantes sont validées automatiquement. Désactivez-le dans Paramètres pour contrôler les paiements Mobile Money.</div>' : ''}\n"
        "    <form class=\"row mb\" id=\"pf\"><input name=\"q\" placeholder=\"Apprenant, référence SMS ou cours\" value=\"${esc(qy.q || '')}\" style=\"max-width:280px\"><button class=\"btn sm ghost\">Rechercher</button>${[['', 'Tous'], ['en_attente', 'À vérifier'], ['valide', 'Validés'], ['refuse', 'Refusés']].map(([k, t]) => `<a class=\"btn sm ${(qy.status || '') === k ? '' : 'ghost'}\" href=\"#/admin/paiements${k ? '?status=' + k : ''}\">${t}</a>`).join('')}</form>\n"
        "    ${payments.length ? `<div class=\"card tablewrap\"><table><tr><th>Date</th><th>Apprenant</th><th>Formation</th><th>Montant</th><th>Moyen / réf.</th><th>Statut</th><th></th></tr>${payments.map(p => `<tr><td class=\"small\">${fdate(p.created_at)}</td><td>${esc(p.learner)}<div class=\"small muted\">${esc(p.phone || '')}</div></td><td>${esc(p.title)}</td><td><b>${p.amount ? num(p.amount) + ' FCFA' : 'Gratuit'}</b></td><td>${esc(METHODS[p.method] || p.method)}<div class=\"small muted\">${esc(p.reference)}</div></td><td>${badge(p.status)}</td>\n"
        "      <td><div class=\"row\" style=\"gap:6px;flex-wrap:nowrap\">${p.status === 'en_attente' ? `<button class=\"btn sm\" data-p=\"valide:${p.id}\">Valider</button><button class=\"btn sm red\" data-p=\"refuse:${p.id}\">Refuser</button>` : ''}<button class=\"btn sm red\" data-pdel=\"${p.id}\">Supprimer</button></div></td></tr>`).join('')}</table></div>` : '<div class=\"card empty\">Aucun paiement.</div>'}`, b);\n"
        "  $('#pf').onsubmit = e => { e.preventDefault(); const pp = new URLSearchParams(); if (qy.status) pp.set('status', qy.status); const qv = e.target.q.value.trim(); if (qv) pp.set('q', qv); go('#/admin/paiements' + (pp.toString() ? '?' + pp : '')); };\n"
        "  $$('[data-p]').forEach(btn => btn.onclick = async () => { const [decision, id] = btn.dataset.p.split(':'); try { await api(`/admin/payments/${id}/decision`, { method: 'POST', body: { decision } }); toast('Mis à jour', 'ok'); route(); } catch (x) { toast(x.message, 'err'); } });\n"
        "  $$('[data-pdel]').forEach(btn => btn.onclick = async () => { if (!confirm('Supprimer définitivement ce paiement / cette inscription ?')) return; try { await api('/admin/payments/' + btn.dataset.pdel, { method: 'DELETE' }); toast('Paiement supprimé', 'ok'); route(); } catch (x) { toast(x.message, 'err'); } });"
    )
    src, c = replace_once_or_note(src, old_pay_route, new_pay_route, "dash.js: recherche et suppression sur #/admin/paiements", "data-pdel")
    changed = changed or c

    # 4) Utilisateurs : Modifier (nom, email, tel, rôle, statut, mot de passe optionnel) + Supprimer
    old_user_btn = """<td><div class="row" style="gap:6px">${u.status === 'en_attente' ? `<button class="btn sm" data-u="actif:${u.id}:${u.role}">Approuver</button>` : ''}${u.status === 'actif' && u.id !== S.user.id ? `<button class="btn sm red" data-u="suspendu:${u.id}:${u.role}">Suspendre</button>` : ''}${u.status === 'suspendu' ? `<button class="btn sm ghost" data-u="actif:${u.id}:${u.role}">Réactiver</button>` : ''}</div></td></tr>`).join('')}</table></div>`, b);"""
    new_user_btn = """<td><div class="row" style="gap:6px;flex-wrap:wrap"><button class="btn sm ghost" data-ue="${u.id}">Modifier</button>${u.status === 'en_attente' ? `<button class="btn sm" data-u="actif:${u.id}:${u.role}">Approuver</button>` : ''}${u.status === 'actif' && u.id !== S.user.id ? `<button class="btn sm red" data-u="suspendu:${u.id}:${u.role}">Suspendre</button>` : ''}${u.status === 'suspendu' ? `<button class="btn sm ghost" data-u="actif:${u.id}:${u.role}">Réactiver</button>` : ''}${u.id !== S.user.id ? `<button class="btn sm red" data-udel="${u.id}">Supprimer</button>` : ''}</div></td></tr>`).join('')}</table></div>`, b);"""
    src, c = replace_once_or_note(src, old_user_btn, new_user_btn, "dash.js: boutons Modifier & Supprimer sur #/admin/utilisateurs", "data-ue=")
    changed = changed or c

    old_user_handlers = """  $$('[data-u]').forEach(btn => btn.onclick = async () => { const [status, id, role] = btn.dataset.u.split(':'); try { await api('/admin/users/' + id, { method: 'PUT', body: { status, role } }); toast('Mis à jour', 'ok'); route(); } catch (x) { toast(x.message, 'err'); } });"""
    new_user_handlers = """  $$('[data-u]').forEach(btn => btn.onclick = async () => { const [status, id, role] = btn.dataset.u.split(':'); try { await api('/admin/users/' + id, { method: 'PUT', body: { status, role } }); toast('Mis à jour', 'ok'); route(); } catch (x) { toast(x.message, 'err'); } });
  $$('[data-ue]').forEach(btn => btn.onclick = () => {
    const u = users.find(x => x.id === +btn.dataset.ue); if (!u) return;
    modal(`<h3>Modifier l'utilisateur</h3><form id="ef"><label style="margin-top:0">Nom complet</label><input name="name" required value="${esc(u.name)}"><label>E-mail</label><input type="email" name="email" required value="${esc(u.email)}"><label>Téléphone</label><input name="phone" value="${esc(u.phone || '')}"><div class="grid2"><div><label>Rôle</label><select name="role">${['apprenant', 'formateur', 'admin'].map(r => `<option ${u.role === r ? 'selected' : ''}>${r}</option>`).join('')}</select></div><div><label>Statut</label><select name="status">${['actif', 'en_attente', 'suspendu'].map(st => `<option ${u.status === st ? 'selected' : ''}>${st}</option>`).join('')}</select></div></div><label>Nouveau mot de passe (laisser vide pour ne pas changer)</label><input name="password" minlength="6" placeholder="Optionnel (6 car. min.)"><div id="e"></div><div class="row spread mt"><button type="button" class="btn ghost" onclick="closeModal()">Annuler</button><button class="btn">Enregistrer</button></div></form>`);
    $('#ef').onsubmit = e => { e.preventDefault(); api('/admin/users/' + u.id, { method: 'PUT', body: Object.fromEntries(new FormData(e.target)) }).then(() => { closeModal(); toast('Utilisateur mis à jour', 'ok'); route(); }).catch(x => err($('#e'), x.message)); };
  });
  $$('[data-udel]').forEach(btn => btn.onclick = async () => {
    if (!confirm('Supprimer définitivement ce compte utilisateur ?')) return;
    try { await api('/admin/users/' + btn.dataset.udel, { method: 'DELETE' }); toast('Utilisateur supprimé', 'ok'); route(); } catch (x) { toast(x.message, 'err'); }
  });"""
    src, c = replace_once_or_note(src, old_user_handlers, new_user_handlers, "dash.js: handlers Modifier (modale) & Supprimer utilisateurs", "$$('[data-ue]')")
    changed = changed or c

    # 5) Reversements : bouton Supprimer sur l'historique
    old_payout_tbl = """<h2 class="mt2">Historique</h2>${d.history.length ? `<div class="card tablewrap"><table><tr><th>Date</th><th>Formateur</th><th>Montant</th><th>Note</th></tr>${d.history.map(h => `<tr><td>${fdate(h.created_at)}</td><td>${esc(h.name)}</td><td>${num(h.amount)} FCFA</td><td>${esc(h.note)}</td></tr>`).join('')}</table></div>` : '<p class="muted">Aucun reversement enregistré.</p>'}`, b);"""
    new_payout_tbl = """<h2 class="mt2">Historique</h2>${d.history.length ? `<div class="card tablewrap"><table><tr><th>Date</th><th>Formateur</th><th>Montant</th><th>Note</th><th></th></tr>${d.history.map(h => `<tr><td>${fdate(h.created_at)}</td><td>${esc(h.name)}</td><td>${num(h.amount)} FCFA</td><td>${esc(h.note)}</td><td>${h.id ? `<button class="btn sm red" data-rdel="${h.id}">Supprimer</button>` : ''}</td></tr>`).join('')}</table></div>` : '<p class="muted">Aucun reversement enregistré.</p>'}`, b);
  $$('[data-rdel]').forEach(btn => btn.onclick = async () => {
    if (!confirm('Supprimer cette ligne de reversement ?')) return;
    try { await api('/admin/payouts/' + btn.dataset.rdel, { method: 'DELETE' }); toast('Reversement supprimé', 'ok'); route(); } catch (x) { toast(x.message, 'err'); }
  });"""
    src, c = replace_once_or_note(src, old_payout_tbl, new_payout_tbl, "dash.js: suppression d'un reversement sur #/admin/reversements", "data-rdel")
    changed = changed or c

    # 6) Nouvelles pages #/admin/avis et #/admin/certificats
    if DASH_MARKER in src:
        print("  [SKIP] dash.js: vues Avis & Certificats déjà ajoutées")
    else:
        src = src.rstrip() + "\n" + DASH_NEW_ROUTES
        print("  [OK]   dash.js: ajout des vues #/admin/avis et #/admin/certificats")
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

    print(f"Application Batch 8 Admin CRUD sur {root} (dry_run={args.dry_run})")
    results = [
        patch_server_py(root, args.dry_run),
        patch_dash_js(root, args.dry_run),
    ]
    print(f"Terminé — {sum(results)} fichier(s) modifié(s).")


if __name__ == "__main__":
    main()
