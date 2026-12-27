#!/usr/bin/env python3
"""Patch chirurgical Batch 13 (Réinitialisation de mot de passe via Brevo API) :
1. Table password_resets (token_hash SHA-256, expiration 1 h, usage unique).
2. Envoi d'e-mail transactionnel HTTPS via API Brevo (stdlib urllib, zéro dépendance).
   Variables Vercel requises : BREVO_API_KEY, MAIL_FROM, MAIL_FROM_NAME.
3. Endpoints :
   - POST /api/auth/forgot (anti-énumération, rate-limité, envoi e-mail Brevo)
   - POST /api/auth/reset (vérifie token, MAJ PBKDF2, révoque toutes les sessions actives)
   - POST /api/admin/users/:id/reset-link (fallback admin : génère un lien 1 h copiable)
4. UI :
   - Modale "Mot de passe oublié ?" fonctionnelle sur #/connexion
   - Page publique #/reinitialiser?token=...
   - Bouton "Lien reset" dans #/admin/utilisateurs

Idempotent. Usage : python3 apply_batch13_password_reset.py [--dry-run] [--root .]
"""
import argparse
import pathlib


SERVER_MARKER = "# === BATCH 13 PASSWORD RESET ==="
APP_MARKER = "/* === BATCH 13 PASSWORD RESET UI === */"


def replace_once_or_note(content, old, new, label, already_marker=None):
    if already_marker and already_marker in content:
        print(f"  [SKIP] {label} (déjà appliqué)")
        return content, False
    if old in content:
        print(f"  [OK]   {label}")
        return content.replace(old, new, 1), True
    print(f"  [WARN] {label} (motif introuvable — vérifie manuellement)")
    return content, False


SERVER_SQLITE_TABLE = """CREATE TABLE IF NOT EXISTS password_resets(
  token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  expires INTEGER NOT NULL, used_at TEXT DEFAULT '', created_at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS i_pr_user ON password_resets(user_id);"""

SERVER_ROUTES = """
# === BATCH 13 PASSWORD RESET ===
def _send_brevo_email(to_email, to_name, subject, html_body):
    key = os.environ.get("BREVO_API_KEY", "").strip()
    if not key:
        return False, "BREVO_API_KEY absente"
    sender_email = os.environ.get("MAIL_FROM", "contact@mindgraphix.com").strip()
    sender_name = os.environ.get("MAIL_FROM_NAME", "Savoir Faso Académie").strip()
    payload = json.dumps({
        "sender": {"name": sender_name, "email": sender_email},
        "to": [{"email": to_email, "name": to_name or to_email}],
        "subject": subject,
        "htmlContent": html_body,
    }).encode("utf-8")
    req = urllib.request.Request(
        "https://api.brevo.com/v3/smtp/email",
        data=payload,
        headers={
            "api-key": key,
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=12) as resp:
            return 200 <= resp.status < 300, f"HTTP {resp.status}"
    except Exception as exc:
        return False, str(exc)[:180]


def _make_reset_link(ctx, user_id):
    raw_token = secrets.token_urlsafe(32)
    ex("DELETE FROM password_resets WHERE user_id=? AND (used_at='' OR used_at IS NULL)", (user_id,))
    ex(
        "INSERT INTO password_resets(token_hash,user_id,expires,used_at,created_at) VALUES(?,?,?,?,?)",
        (sha(raw_token), user_id, int(time.time()) + 3600, "", now()),
    )
    host = (ctx.h.headers.get("Host") or "academie.mindgraphix.com").strip()
    scheme = "http" if host.startswith(("localhost", "127.0.0.1")) else "https"
    base = os.environ.get("PUBLIC_BASE_URL", f"{scheme}://{host}").rstrip("/")
    return f"{base}/#/reinitialiser?token={raw_token}"


@route("POST", "/api/auth/forgot")
def api_auth_forgot(ctx):
    ip = (ctx.h.headers.get("X-Forwarded-For") or "").split(",")[0].strip() or getattr(ctx.h, "client_address", ("unknown", 0))[0]
    if too_many_failures("fp|" + ip):
        bad("Trop de demandes. Réessayez dans quelques minutes.", 429)
    add_failure("fp|" + ip)
    email = ctx.s("email", maxlen=150).lower().strip()
    if not email or "@" not in email:
        bad("Veuillez saisir une adresse e-mail valide.")
    u = q1("SELECT id, name, email, status FROM users WHERE LOWER(email)=?", (email,))
    if u and u["status"] != "suspendu":
        link = _make_reset_link(ctx, u["id"])
        safe_name = html.escape(u["name"] or "")
        body = (
            f"<div style='font-family:system-ui,Arial,sans-serif;max-width:560px;margin:0 auto;color:#0f172a'>"
            f"<h2 style='color:#0A2A20'>Réinitialisation de votre mot de passe</h2>"
            f"<p>Bonjour {safe_name},</p>"
            f"<p>Vous avez demandé à réinitialiser le mot de passe de votre compte <b>Savoir Faso Académie</b>.</p>"
            f"<p style='margin:24px 0'><a href='{html.escape(link)}' style='background:#0A2A20;color:#ffffff;padding:12px 22px;border-radius:10px;text-decoration:none;font-weight:600;display:inline-block'>Choisir un nouveau mot de passe</a></p>"
            f"<p style='color:#475569;font-size:14px'>Ce lien est valable <b>1 heure</b> et à usage unique. Si vous n'êtes pas à l'origine de cette demande, ignorez simplement cet e-mail.</p>"
            f"<hr style='border:0;border-top:1px solid #e2e8f0;margin:24px 0'>"
            f"<p style='color:#64748b;font-size:12px'>Savoir Faso Académie · contact@mindgraphix.com</p></div>"
        )
        ok, info = _send_brevo_email(u["email"], u["name"], "Réinitialisation de votre mot de passe — Savoir Faso Académie", body)
        if "_audit" in globals():
            _audit(ctx, "reset_demande", "user", u["id"], f"Envoi Brevo: {'OK' if ok else 'ERREUR (' + info + ')'}", actor_id=u["id"], actor_name=u["name"])
    # Réponse volontairement identique (anti-énumération d'e-mails)
    return {"ok": True, "message": "Si cette adresse est associée à un compte, un lien de réinitialisation vient d'être envoyé."}


@route("POST", "/api/auth/reset")
def api_auth_reset(ctx):
    token = ctx.s("token", maxlen=160).strip()
    pw = ctx.s("password", maxlen=200)
    if len(token) < 16:
        bad("Lien de réinitialisation invalide ou incomplet.")
    if len(pw) < 6:
        bad("Le mot de passe doit contenir au moins 6 caractères.")
    th = sha(token)
    row = q1("SELECT token_hash, user_id, expires, used_at FROM password_resets WHERE token_hash=?", (th,))
    if not row or row["used_at"]:
        bad("Ce lien est invalide ou a déjà été utilisé.", 400)
    if int(row["expires"]) < int(time.time()):
        bad("Ce lien a expiré. Demandez un nouveau lien.", 400)
    h, salt = hash_pw(pw)
    ex("UPDATE users SET pw_hash=?, pw_salt=? WHERE id=?", (h, salt, row["user_id"]))
    ex("UPDATE password_resets SET used_at=? WHERE token_hash=?", (now(), th))
    ex("DELETE FROM sessions WHERE user_id=?", (row["user_id"],))
    u = q1("SELECT name FROM users WHERE id=?", (row["user_id"],))
    if "_audit" in globals():
        _audit(ctx, "mot_de_passe_reinitialise", "user", row["user_id"], "Mot de passe réinitialisé via lien sécurisé (sessions révoquées)", actor_id=row["user_id"], actor_name=(u["name"] if u else ""))
    return {"ok": True}


@route("POST", r"/api/admin/users/(\\d+)/reset-link", "admin")
def api_a_user_reset_link(ctx, uid):
    uid = int(uid)
    u = q1("SELECT id, name, email FROM users WHERE id=?", (uid,))
    if not u:
        bad("Utilisateur introuvable", 404)
    link = _make_reset_link(ctx, uid)
    if "_audit" in globals():
        _audit(ctx, "reset_lien_admin", "user", uid, f"Lien de réinitialisation généré pour {u['email']}")
    return {"link": link, "email": u["email"], "name": u["name"]}
"""


def patch_server_py(root, dry_run):
    p = root / "server.py"
    src = p.read_text(encoding="utf-8")
    changed = False

    # 1) S'assurer que import html est présent
    if "\nimport html\n" not in src and not src.startswith("import html\n"):
        old_imp = "import decimal\n"
        if old_imp in src:
            src = src.replace(old_imp, "import decimal\nimport html\n", 1)
            print("  [OK]   server.py: ajout import html")
            changed = True
    else:
        print("  [SKIP] server.py: import html déjà présent")

    # 2) Table SQLite password_resets
    old_idx = "CREATE INDEX IF NOT EXISTS i_enr_course ON enrollments(course_id);"
    new_idx = old_idx + "\n" + SERVER_SQLITE_TABLE
    src, c = replace_once_or_note(src, old_idx, new_idx, "server.py: table SQLite password_resets", "CREATE TABLE IF NOT EXISTS password_resets")
    changed = changed or c

    # 3) Ajout des routes Batch 13
    if SERVER_MARKER in src:
        print("  [SKIP] server.py: routes Batch 13 déjà ajoutées")
    else:
        anchor = "# ---------------------------------------------------------------- données de démonstration"
        if anchor in src:
            src = src.replace(anchor, SERVER_ROUTES + "\n\n" + anchor, 1)
            print("  [OK]   server.py: ajout Brevo API + /api/auth/forgot + /api/auth/reset + /api/admin/users/:id/reset-link")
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
    if "CREATE TABLE IF NOT EXISTS password_resets" in src:
        print("  [SKIP] supabase/schema.sql: password_resets déjà présente")
        return False
    block = """
-- === BATCH 13 PASSWORD RESET ===
CREATE TABLE IF NOT EXISTS password_resets (
  token_hash TEXT PRIMARY KEY,
  user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  expires BIGINT NOT NULL,
  used_at TEXT DEFAULT '',
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS i_pr_user ON password_resets(user_id);
"""
    src = src.rstrip() + "\n" + block
    print("  [OK]   supabase/schema.sql: ajout table password_resets")
    if not dry_run:
        p.write_text(src, encoding="utf-8")
    return True


APP_RESET_ROUTE = """
/* === BATCH 13 PASSWORD RESET UI === */
on(/^\\/reinitialiser$/, async (_, qy) => {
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
    'Sécurisez votre compte.', 'Ce lien expire au bout d\\'une heure et ne peut être utilisé qu\\'une seule fois.'), { page: 'auth', dark: true });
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
"""


def patch_app_js(root, dry_run):
    p = root / "public" / "app.js"
    src = p.read_text(encoding="utf-8")
    changed = False

    # 1) Remplacer la modale #forgot-pw par un vrai formulaire API /auth/forgot
    old_fp = """  const fp = $('#forgot-pw'); if (fp) fp.onclick = e => { e.preventDefault(); const mail = S.cfg?.settings?.contact_email || 'contact@baobab-academie.bf'; const tel = S.cfg?.settings?.contact_phone || ''; modal(`<h3>Réinitialiser votre mot de passe</h3><p>Pour sécuriser votre compte, contactez notre équipe depuis l'adresse e-mail liée à votre inscription :</p><p><b>${esc(mail)}</b>${tel ? `<br><span>${esc(tel)}</span>` : ''}</p><div class="right mt"><button class="btn ghost" onclick="closeModal()">Fermer</button></div>`); };"""
    new_fp = """  const fp = $('#forgot-pw');
  if (fp) fp.onclick = e => {
    e.preventDefault();
    modal(`<h3>Réinitialiser votre mot de passe</h3>
      <p class="muted">Entrez l'adresse e-mail de votre compte : vous recevrez un lien valable 1 heure.</p>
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
  };"""
    src, c = replace_once_or_note(src, old_fp, new_fp, "app.js: modale Mot de passe oublié branchée sur /api/auth/forgot", "/auth/forgot")
    changed = changed or c

    # 2) Ajouter la route #/reinitialiser
    if APP_MARKER in src:
        print("  [SKIP] app.js: route #/reinitialiser déjà ajoutée")
    else:
        src = src.rstrip() + "\n" + APP_RESET_ROUTE
        print("  [OK]   app.js: ajout route publique #/reinitialiser")
        changed = True

    if changed and not dry_run:
        p.write_text(src, encoding="utf-8")
    return changed


def patch_dash_js(root, dry_run):
    p = root / "public" / "dash.js"
    src = p.read_text(encoding="utf-8")
    changed = False

    old_btn = """<button class="btn sm ghost" data-ue="${u.id}">Modifier</button>"""
    new_btn = """<button class="btn sm ghost" data-ue="${u.id}">Modifier</button><button class="btn sm ghost" data-url="${u.id}">Lien reset</button>"""
    src, c = replace_once_or_note(src, old_btn, new_btn, "dash.js: bouton Lien reset sur #/admin/utilisateurs", "data-url=")
    changed = changed or c

    old_h = """  $$('[data-ue]').forEach(btn => btn.onclick = () => {"""
    new_h = """  $$('[data-url]').forEach(btn => btn.onclick = async () => {
    try {
      const r = await api(`/admin/users/${btn.dataset.url}/reset-link`, { method: 'POST', body: {} });
      modal(`<h3>Lien de réinitialisation</h3><p class="muted">Pour <b>${esc(r.name)}</b> (${esc(r.email)}). Valable 1 heure, usage unique.</p><input id="rlink" readonly value="${esc(r.link)}" style="width:100%"><div class="row spread mt"><button class="btn ghost" onclick="closeModal()">Fermer</button><button class="btn dark" id="cp-rlink">Copier le lien</button></div>`);
      $('#cp-rlink').onclick = () => { const inp = $('#rlink'); inp.select(); navigator.clipboard?.writeText(r.link).then(() => toast('Lien copié !', 'ok')).catch(() => { document.execCommand('copy'); toast('Lien copié !', 'ok'); }); };
    } catch (x) { toast(x.message, 'err'); }
  });
  $$('[data-ue]').forEach(btn => btn.onclick = () => {"""
    src, c = replace_once_or_note(src, old_h, new_h, "dash.js: handler bouton Lien reset (modale copiable)", "cp-rlink")
    changed = changed or c

    if changed and not dry_run:
        p.write_text(src, encoding="utf-8")
    return changed


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--root", default=".")
    args = parser.parse_args()
    root = pathlib.Path(args.root).resolve()

    print(f"Application Batch 13 (Reset mot de passe Brevo API) sur {root} (dry_run={args.dry_run})")
    results = [
        patch_server_py(root, args.dry_run),
        patch_schema_sql(root, args.dry_run),
        patch_app_js(root, args.dry_run),
        patch_dash_js(root, args.dry_run),
    ]
    print(f"Terminé — {sum(results)} fichier(s) modifié(s).")


if __name__ == "__main__":
    main()
