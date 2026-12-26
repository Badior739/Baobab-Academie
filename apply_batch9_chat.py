#!/usr/bin/env python3
"""Patch chirurgical Batch 9 :
1. Espace Discussions / Q&R dans chaque formation (#/apprendre/:id/discussions).
2. Chat privé Admin ↔ Formateur (#/formateur/messages et #/admin/messages).
Idempotent. Usage : python3 apply_batch9_chat.py [--dry-run] [--root .]
"""
import argparse
import pathlib


SERVER_MARKER = "# === BATCH 9 DISCUSSIONS & STAFF CHAT ==="
LEARN_MARKER = "/* === BATCH 9 DISCUSSIONS UI === */"
DASH_MARKER = "/* === BATCH 9 STAFF CHAT UI === */"


def replace_once_or_note(content, old, new, label, already_marker=None):
    if already_marker and already_marker in content:
        print(f"  [SKIP] {label} (déjà appliqué)")
        return content, False
    if old in content:
        print(f"  [OK]   {label}")
        return content.replace(old, new, 1), True
    print(f"  [WARN] {label} (motif introuvable — vérifie manuellement)")
    return content, False


SERVER_TABLES_SQLITE = """CREATE TABLE IF NOT EXISTS discussions(
  id INTEGER PRIMARY KEY AUTOINCREMENT, course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  parent_id INTEGER REFERENCES discussions(id) ON DELETE CASCADE,
  body TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS staff_messages(
  id INTEGER PRIMARY KEY AUTOINCREMENT, instructor_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  sender_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  body TEXT NOT NULL, created_at TEXT NOT NULL);"""

SERVER_ROUTES = """
# === BATCH 9 DISCUSSIONS & STAFF CHAT ===
@route("GET", r"/api/courses/(\\d+)/discussions", "auth")
def api_disc_list(ctx, cid):
    c = get_course(int(cid))
    if not c:
        bad("Formation introuvable", 404)
    if not has_access(ctx.user, c):
        bad("Inscription requise", 403)
    rows = q(
        "SELECT d.id, d.course_id, d.user_id, d.parent_id, d.body, d.created_at, "
        "u.name AS author_name, u.role AS author_role "
        "FROM discussions d JOIN users u ON u.id=d.user_id "
        "WHERE d.course_id=? ORDER BY d.id ASC LIMIT 400",
        (c["id"],),
    )
    by_id = {}
    roots = []
    for r in rows:
        r["is_instructor"] = r["user_id"] == c["instructor_id"]
        r["can_delete"] = (
            ctx.user["role"] == "admin"
            or ctx.user["id"] == c["instructor_id"]
            or ctx.user["id"] == r["user_id"]
        )
        r["replies"] = []
        by_id[r["id"]] = r
    for r in rows:
        if r["parent_id"] and r["parent_id"] in by_id:
            by_id[r["parent_id"]]["replies"].append(r)
        else:
            roots.append(r)
    roots.reverse()
    return {"discussions": roots}


@route("POST", r"/api/courses/(\\d+)/discussions", "auth")
def api_disc_add(ctx, cid):
    c = get_course(int(cid))
    if not c:
        bad("Formation introuvable", 404)
    if not has_access(ctx.user, c):
        bad("Inscription requise", 403)
    body = ctx.s("body", maxlen=2000)
    if len(body) < 2:
        bad("Écrivez un message d'au moins 2 caractères")
    parent_id = ctx.i("parent_id") or None
    if parent_id:
        p = q1("SELECT id FROM discussions WHERE id=? AND course_id=?", (parent_id, c["id"]))
        if not p:
            bad("Message parent introuvable", 404)
    did = ex(
        "INSERT INTO discussions(course_id,user_id,parent_id,body,created_at) VALUES(?,?,?,?,?)",
        (c["id"], ctx.user["id"], parent_id, body, now()),
    )
    return {"id": did}


@route("DELETE", r"/api/discussions/(\\d+)", "auth")
def api_disc_del(ctx, did):
    d = q1("SELECT id, course_id, user_id FROM discussions WHERE id=?", (int(did),))
    if not d:
        bad("Message introuvable", 404)
    c = q1("SELECT instructor_id FROM courses WHERE id=?", (d["course_id"],))
    if not (
        ctx.user["role"] == "admin"
        or ctx.user["id"] == d["user_id"]
        or (c and ctx.user["id"] == c["instructor_id"])
    ):
        bad("Accès refusé", 403)
    ex("DELETE FROM discussions WHERE id=?", (d["id"],))
    return {"ok": True}


@route("GET", "/api/staff/messages", ("formateur", "admin"))
def api_staff_msgs(ctx):
    if ctx.user["role"] == "formateur":
        iid = ctx.user["id"]
        msgs = q(
            "SELECT m.id, m.instructor_id, m.sender_id, m.body, m.created_at, "
            "u.name AS sender_name, u.role AS sender_role "
            "FROM staff_messages m JOIN users u ON u.id=m.sender_id "
            "WHERE m.instructor_id=? ORDER BY m.id ASC LIMIT 300",
            (iid,),
        )
        for m in msgs:
            m["can_delete"] = m["sender_id"] == ctx.user["id"]
        return {"instructor_id": iid, "messages": msgs}
    # admin
    threads = q(
        "SELECT u.id, u.name, u.email, u.status, "
        "(SELECT COUNT(*) FROM staff_messages m WHERE m.instructor_id=u.id) AS count, "
        "(SELECT MAX(m.created_at) FROM staff_messages m WHERE m.instructor_id=u.id) AS last_at, "
        "(SELECT m2.body FROM staff_messages m2 WHERE m2.instructor_id=u.id ORDER BY m2.id DESC LIMIT 1) AS last_body "
        "FROM users u WHERE u.role='formateur' OR u.id IN (SELECT DISTINCT instructor_id FROM staff_messages) "
        "ORDER BY COALESCE((SELECT MAX(m.id) FROM staff_messages m WHERE m.instructor_id=u.id), 0) DESC, u.id DESC"
    )
    sel = ctx.query.get("instructor_id", "")
    iid = int(sel) if sel.isdigit() else (threads[0]["id"] if threads else 0)
    msgs = []
    if iid:
        msgs = q(
            "SELECT m.id, m.instructor_id, m.sender_id, m.body, m.created_at, "
            "u.name AS sender_name, u.role AS sender_role "
            "FROM staff_messages m JOIN users u ON u.id=m.sender_id "
            "WHERE m.instructor_id=? ORDER BY m.id ASC LIMIT 300",
            (iid,),
        )
        for m in msgs:
            m["can_delete"] = True
    return {"threads": threads, "instructor_id": iid, "messages": msgs}


@route("POST", "/api/staff/messages", ("formateur", "admin"))
def api_staff_msg_add(ctx):
    body = ctx.s("body", maxlen=2000)
    if len(body) < 1:
        bad("Écrivez un message")
    if ctx.user["role"] == "formateur":
        iid = ctx.user["id"]
    else:
        iid = ctx.i("instructor_id")
        if not iid or not q1("SELECT 1 FROM users WHERE id=?", (iid,)):
            bad("Choisissez un formateur valide")
    mid = ex(
        "INSERT INTO staff_messages(instructor_id,sender_id,body,created_at) VALUES(?,?,?,?)",
        (iid, ctx.user["id"], body, now()),
    )
    return {"id": mid}


@route("DELETE", r"/api/staff/messages/(\\d+)", ("formateur", "admin"))
def api_staff_msg_del(ctx, mid):
    m = q1("SELECT id, sender_id FROM staff_messages WHERE id=?", (int(mid),))
    if not m:
        bad("Message introuvable", 404)
    if ctx.user["role"] != "admin" and m["sender_id"] != ctx.user["id"]:
        bad("Accès refusé", 403)
    ex("DELETE FROM staff_messages WHERE id=?", (m["id"],))
    return {"ok": True}
"""


def patch_server_py(root, dry_run):
    p = root / "server.py"
    src = p.read_text(encoding="utf-8")
    changed = False

    # 1) Ajouter tables dans SCHEMA SQLite
    old_idx = 'CREATE INDEX IF NOT EXISTS i_enr_course ON enrollments(course_id);'
    new_idx = old_idx + "\n" + SERVER_TABLES_SQLITE
    src, c = replace_once_or_note(src, old_idx, new_idx, "server.py: tables SQLite discussions & staff_messages", "CREATE TABLE IF NOT EXISTS discussions")
    changed = changed or c

    # 2) Ajouter discussions & staff_messages dans RETURNING ID de ex()
    old_set = '{"users", "categories", "courses", "sections", "lessons", "enrollments", "quiz_attempts", "payouts"}'
    new_set = '{"users", "categories", "courses", "sections", "lessons", "enrollments", "quiz_attempts", "payouts", "discussions", "staff_messages"}'
    src, c = replace_once_or_note(src, old_set, new_set, "server.py: ajout discussions & staff_messages au RETURNING ID", '"discussions", "staff_messages"')
    changed = changed or c

    # 3) Ajouter les routes
    if SERVER_MARKER in src:
        print("  [SKIP] server.py: routes Batch 9 déjà ajoutées")
    else:
        anchor = "# ---------------------------------------------------------------- données de démonstration"
        if anchor in src:
            src = src.replace(anchor, SERVER_ROUTES + "\n\n" + anchor, 1)
            print("  [OK]   server.py: ajout routes discussions Q&R + staff messages")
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
    if "CREATE TABLE IF NOT EXISTS discussions" in src:
        print("  [SKIP] supabase/schema.sql: tables Batch 9 déjà présentes")
        return False
    block = """
-- === BATCH 9 DISCUSSIONS & STAFF CHAT ===
CREATE TABLE IF NOT EXISTS discussions (
  id BIGSERIAL PRIMARY KEY,
  course_id BIGINT NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
  user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  parent_id BIGINT REFERENCES discussions(id) ON DELETE CASCADE,
  body TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS i_disc_course ON discussions(course_id, id);

CREATE TABLE IF NOT EXISTS staff_messages (
  id BIGSERIAL PRIMARY KEY,
  instructor_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  sender_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  body TEXT NOT NULL,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS i_smsg_inst ON staff_messages(instructor_id, id);
"""
    src = src.rstrip() + "\n" + block
    print("  [OK]   supabase/schema.sql: ajout tables discussions & staff_messages")
    if not dry_run:
        p.write_text(src, encoding="utf-8")
    return True


def patch_learn_js(root, dry_run):
    p = root / "public" / "learn.js"
    src = p.read_text(encoding="utf-8")
    changed = False

    # 1) Ajouter le lien Discussions / Q&R dans la barre latérale du lecteur
    old_side = """<a class="pl ${mode === 'fin' ? 'cur' : ''}" href="#/apprendre/${c.id}/fin">${ck(c.cert.certificate)}<span>Certificat et avis</span></a></aside>`;"""
    new_side = """<a class="pl ${mode === 'fin' ? 'cur' : ''}" href="#/apprendre/${c.id}/fin">${ck(c.cert.certificate)}<span>Certificat et avis</span></a>
    <a class="pl ${mode === 'discussions' ? 'cur' : ''}" href="#/apprendre/${c.id}/discussions">${ico('chat', 16)}<span>Discussions / Q&amp;R</span></a></aside>`;"""
    src, c = replace_once_or_note(src, old_side, new_side, "learn.js: lien Discussions / Q&R dans la sidebar", "mode === 'discussions'")
    changed = changed or c

    # 2) Accepter which === 'discussions' dans le calcul de mode
    old_mode = "const mode = which === 'quiz' ? 'quiz' : which === 'fin' ? 'fin' : 'lesson';"
    new_mode = "const mode = which === 'quiz' ? 'quiz' : which === 'fin' ? 'fin' : which === 'discussions' ? 'discussions' : 'lesson';"
    src, c = replace_once_or_note(src, old_mode, new_mode, "learn.js: mode 'discussions' reconnu", "which === 'discussions'")
    changed = changed or c

    # 3) Conteneur #discbox dans drawPlayer
    old_branch = """  } else if (mode === 'quiz') main = head + '<div id="quizbox"><div class="loading"><span class="spin"></span></div></div>';"""
    new_branch = old_branch + """
  else if (mode === 'discussions') main = head + '<div id="discbox"><div class="loading"><span class="spin"></span></div></div>';"""
    src, c = replace_once_or_note(src, old_branch, new_branch, "learn.js: conteneur #discbox dans drawPlayer", 'id="discbox"')
    changed = changed or c

    # 4) Appel de loadDiscussions(c) dans drawPlayer
    old_call = "  if (mode === 'quiz') loadQuiz(c);"
    new_call = old_call + "\n  if (mode === 'discussions') loadDiscussions(c);"
    src, c = replace_once_or_note(src, old_call, new_call, "learn.js: appel loadDiscussions(c)", "loadDiscussions(c);")
    changed = changed or c

    # 5) Ajouter la fonction async loadDiscussions(c)
    if LEARN_MARKER in src:
        print("  [SKIP] learn.js: fonction loadDiscussions déjà ajoutée")
    else:
        disc_fn = """
/* === BATCH 9 DISCUSSIONS UI === */
async function loadDiscussions(c) {
  const box = $('#discbox');
  if (!box) return;
  let dData;
  try { dData = await api(`/courses/${c.id}/discussions`); }
  catch (x) { box.innerHTML = `<div class="card empty">${esc(x.message)}</div>`; return; }
  const badgeRole = m => m.is_instructor ? '<span class="badge gold">Formateur</span>' : (m.author_role === 'admin' ? '<span class="badge green">Équipe</span>' : '');
  const msgHTML = (m, isReply = false) => `<div class="${isReply ? 'mt' : 'card pad mb'}" style="${isReply ? 'margin-left:20px;padding:12px 14px;background:var(--mist);border-radius:12px;border:1px solid var(--line)' : ''}">
    <div class="row spread" style="gap:8px;flex-wrap:wrap"><div class="row" style="gap:8px;flex-wrap:wrap"><b>${esc(m.author_name)}</b>${badgeRole(m)}<span class="muted small">${fdate(m.created_at)}</span></div>${m.can_delete ? `<button class="btn sm ghost" data-ddel="${m.id}">Supprimer</button>` : ''}</div>
    <p style="margin:8px 0 0;white-space:pre-wrap">${esc(m.body)}</p>
    ${!isReply ? `<div class="mt">${(m.replies || []).map(r => msgHTML(r, true)).join('')}</div>
      <form class="row mt" data-rform="${m.id}" style="gap:8px;flex-wrap:wrap"><input name="body" required maxlength="2000" placeholder="Répondre à cette question…" style="flex:1;min-width:200px"><button class="btn sm ghost">Répondre</button></form>` : ''}
  </div>`;
  box.innerHTML = `<div class="card pad mb"><h3>Poser une question</h3>
    <form id="dform"><textarea name="body" required minlength="2" maxlength="2000" placeholder="Posez une question au formateur ou partagez un conseil avec les autres apprenants…"></textarea><div class="mt"><button class="btn dark">Publier la question</button></div></form></div>
    <h3>Fils de discussion (${dData.discussions.length})</h3>
    ${dData.discussions.length ? dData.discussions.map(m => msgHTML(m, false)).join('') : '<div class="card empty">Aucune question pour le moment. Lancez la discussion !</div>'}`;
  $('#dform').onsubmit = e => {
    e.preventDefault();
    const body = e.target.body.value.trim();
    busy($('button', e.target), async () => {
      try { await api(`/courses/${c.id}/discussions`, { method: 'POST', body: { body } }); toast('Question publiée', 'ok'); loadDiscussions(c); }
      catch (x) { toast(x.message, 'err'); }
    });
  };
  $$('[data-rform]', box).forEach(f => f.onsubmit = e => {
    e.preventDefault();
    const body = f.body.value.trim();
    busy($('button', f), async () => {
      try { await api(`/courses/${c.id}/discussions`, { method: 'POST', body: { parent_id: +f.dataset.rform, body } }); toast('Réponse publiée', 'ok'); loadDiscussions(c); }
      catch (x) { toast(x.message, 'err'); }
    });
  });
  $$('[data-ddel]', box).forEach(b => b.onclick = async () => {
    if (!confirm('Supprimer ce message ?')) return;
    try { await api('/discussions/' + b.dataset.ddel, { method: 'DELETE' }); toast('Message supprimé', 'ok'); loadDiscussions(c); }
    catch (x) { toast(x.message, 'err'); }
  });
}
"""
        src = src.rstrip() + "\n" + disc_fn
        print("  [OK]   learn.js: fonction loadDiscussions(c) ajoutée")
        changed = True

    if changed and not dry_run:
        p.write_text(src, encoding="utf-8")
    return changed

DASH_CHAT_ROUTES = """
/* === BATCH 9 STAFF CHAT UI === */
function renderChatThread(msgs) {
  if (!msgs.length) return '<div class="empty">Aucun message pour le moment. Démarrez la conversation.</div>';
  return `<div style="display:flex;flex-direction:column;gap:10px;max-height:420px;overflow-y:auto;padding:4px 2px">${msgs.map(m => {
    const mine = m.sender_id === S.user.id;
    return `<div style="align-self:${mine ? 'flex-end' : 'flex-start'};max-width:85%;background:${mine ? 'var(--forest)' : 'var(--mist)'};color:${mine ? '#fff' : 'var(--ink)'};padding:10px 14px;border-radius:14px;border:1px solid ${mine ? 'var(--forest)' : 'var(--line)'}">
      <div class="row spread" style="gap:10px;font-size:.78rem;opacity:.82;margin-bottom:4px"><span><b>${esc(m.sender_name)}</b> (${m.sender_role === 'admin' ? 'Admin' : 'Formateur'}) · ${fdate(m.created_at)}</span>${m.can_delete ? `<button type="button" data-mdel="${m.id}" style="background:none;border:0;color:inherit;cursor:pointer;font-size:.75rem;text-decoration:underline;padding:0">Suppr.</button>` : ''}</div>
      <div style="white-space:pre-wrap;line-height:1.45">${esc(m.body)}</div></div>`;
  }).join('')}</div>`;
}

on(/^\\/formateur\\/messages$/, async () => {
  if (!need('formateur', 'admin')) return;
  const d = await api('/staff/messages');
  dashLayout('formateur', 'messages', `<h1>Messages avec l'administration</h1>
    <p class="muted">Échangez directement avec l'équipe (validation de cours, paiements, reversements).</p>
    <div class="card pad mb">${renderChatThread(d.messages || [])}
      <form id="mform" class="row mt" style="gap:8px;flex-wrap:wrap"><input name="body" required maxlength="2000" placeholder="Écrire un message à l'administration…" style="flex:1;min-width:220px"><button class="btn dark">Envoyer</button></form>
    </div>`);
  $('#mform').onsubmit = e => {
    e.preventDefault();
    const body = e.target.body.value.trim();
    busy($('button', e.target), async () => {
      try { await api('/staff/messages', { method: 'POST', body: { body } }); route(); }
      catch (x) { toast(x.message, 'err'); }
    });
  };
  $$('[data-mdel]').forEach(b => b.onclick = async () => {
    if (!confirm('Supprimer ce message ?')) return;
    try { await api('/staff/messages/' + b.dataset.mdel, { method: 'DELETE' }); route(); }
    catch (x) { toast(x.message, 'err'); }
  });
});

on(/^\\/admin\\/messages$/, async (_, qy) => {
  if (!need('admin')) return;
  const qs = qy.instructor_id ? '?instructor_id=' + encodeURIComponent(qy.instructor_id) : '';
  const [d, { b }] = await Promise.all([api('/staff/messages' + qs), adminBadges()]);
  const threads = d.threads || [];
  const activeId = d.instructor_id || 0;
  dashLayout('admin', 'messages', `<h1>Messages formateurs</h1>
    <p class="muted">Discussion privée directe entre l'administration et chaque formateur.</p>
    ${threads.length ? `<div class="grid2" style="grid-template-columns:280px minmax(0,1fr);align-items:start;gap:16px">
      <div class="card" style="overflow:hidden">${threads.map(t => `<a href="#/admin/messages?instructor_id=${t.id}" style="display:block;padding:12px 14px;border-bottom:1px solid var(--line);text-decoration:none;background:${t.id === activeId ? 'var(--mint)' : '#fff'};color:var(--ink)"><div class="row spread"><b>${esc(t.name)}</b>${t.count ? `<span class="badge gold">${t.count}</span>` : ''}</div><div class="small muted">${esc(t.last_body ? t.last_body.slice(0, 48) : 'Aucun message')}</div></a>`).join('')}</div>
      <div class="card pad">${activeId ? `${renderChatThread(d.messages || [])}
        <form id="amform" class="row mt" style="gap:8px;flex-wrap:wrap"><input name="body" required maxlength="2000" placeholder="Répondre au formateur…" style="flex:1;min-width:220px"><button class="btn dark">Envoyer</button></form>` : '<div class="empty">Choisissez un formateur.</div>'}</div>
    </div>` : '<div class="card empty">Aucun formateur inscrit pour le moment.</div>'}`, b);
  const f = $('#amform');
  if (f) f.onsubmit = e => {
    e.preventDefault();
    const body = f.body.value.trim();
    busy($('button', f), async () => {
      try { await api('/staff/messages', { method: 'POST', body: { instructor_id: activeId, body } }); route(); }
      catch (x) { toast(x.message, 'err'); }
    });
  };
  $$('[data-mdel]').forEach(b => b.onclick = async () => {
    if (!confirm('Supprimer ce message ?')) return;
    try { await api('/staff/messages/' + b.dataset.mdel, { method: 'DELETE' }); route(); }
    catch (x) { toast(x.message, 'err'); }
  });
});
"""


def patch_dash_js(root, dry_run):
    p = root / "public" / "dash.js"
    src = p.read_text(encoding="utf-8")
    changed = False

    # Menu admin : ajouter Messages
    old_admin_nav = "['certificats', 'award', 'Certificats'], ['categories', 'folder', 'Catégories']"
    new_admin_nav = "['certificats', 'award', 'Certificats'], ['messages', 'chat', 'Messages'], ['categories', 'folder', 'Catégories']"
    src, c = replace_once_or_note(src, old_admin_nav, new_admin_nav, "dash.js: lien Messages dans le menu admin", "['messages', 'chat', 'Messages']")
    changed = changed or c

    # Menu formateur : ajouter Messages
    old_inst_nav = "['revenus', 'cash', 'Mes revenus']];"
    new_inst_nav = "['revenus', 'cash', 'Mes revenus'], ['messages', 'chat', 'Messages']];"
    src, c = replace_once_or_note(src, old_inst_nav, new_inst_nav, "dash.js: lien Messages dans le menu formateur", "['messages', 'chat', 'Messages']];")
    changed = changed or c

    if DASH_MARKER in src:
        print("  [SKIP] dash.js: vues chat staff déjà ajoutées")
    else:
        src = src.rstrip() + "\n" + DASH_CHAT_ROUTES
        print("  [OK]   dash.js: ajout des vues #/formateur/messages et #/admin/messages")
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

    print(f"Application Batch 9 (Discussions Q&R + Chat Admin↔Formateur) sur {root} (dry_run={args.dry_run})")
    results = [
        patch_server_py(root, args.dry_run),
        patch_schema_sql(root, args.dry_run),
        patch_learn_js(root, args.dry_run),
        patch_dash_js(root, args.dry_run),
    ]
    print(f"Terminé — {sum(results)} fichier(s) modifié(s).")


if __name__ == "__main__":
    main()
