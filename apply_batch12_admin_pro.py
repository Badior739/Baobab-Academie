#!/usr/bin/env python3
"""Patch chirurgical Batch 12 (Admin Pro — Courbes SVG + Protection paiements + Sessions & Audit) :
1. Protection comptable des paiements :
   - DELETE /api/admin/payments/:id bloqué en HTTP 403 (aucune suppression définitive).
   - Annulation tracée (decision='annule', motif obligatoire) :
     * inscrite dans audit_logs ;
     * si le paiement était déjà 'valide', notification automatique au formateur dans staff_messages.
   - Remplace le bouton Supprimer sur #/admin/paiements par Annuler (modale motif obligatoire).
2. Historique des sessions & Journal d'audit (#/admin/sessions) :
   - Table audit_logs + colonnes ip_mask / ua_short / created_at dans sessions.
   - Trace automatique des connexions, révocations de session, décisions de paiement.
   - Bouton "Déconnecter" sur chaque session active (POST /api/admin/sessions/revoke).
3. Design & vraies courbes SVG natives dans #/admin (100% compatible CSP, zéro lib externe) :
   - GET /api/admin/insights (séries continues 14 j / 30 j, répartition moyens de paiement, entonnoir).
   - Courbes SVG avec zone dégradée, grille légère, points & tooltips natifs.

Idempotent. Usage : python3 apply_batch12_admin_pro.py [--dry-run] [--root .]
"""
import argparse
import pathlib


SERVER_MARKER = "# === BATCH 12 ADMIN PRO ==="
DASH_MARKER = "/* === BATCH 12 ADMIN PRO UI === */"


def replace_once_or_note(content, old, new, label, already_marker=None):
    if already_marker and already_marker in content:
        print(f"  [SKIP] {label} (déjà appliqué)")
        return content, False
    if old in content:
        print(f"  [OK]   {label}")
        return content.replace(old, new, 1), True
    print(f"  [WARN] {label} (motif introuvable — vérifie manuellement)")
    return content, False


SERVER_SQLITE_AUDIT = """CREATE TABLE IF NOT EXISTS audit_logs(
  id INTEGER PRIMARY KEY AUTOINCREMENT, actor_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
  actor_name TEXT DEFAULT '', action TEXT NOT NULL, target_type TEXT DEFAULT '',
  target_id TEXT DEFAULT '', details TEXT DEFAULT '', ip_mask TEXT DEFAULT '',
  ua_short TEXT DEFAULT '', created_at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS i_audit_created ON audit_logs(created_at DESC);"""

SERVER_HELPERS_AND_ROUTES = """
# === BATCH 12 ADMIN PRO ===
def _mask_ip(raw_ip):
    ip = (raw_ip or "").strip()
    if not ip:
        return ""
    if "." in ip:
        parts = ip.split(".")
        if len(parts) == 4:
            return f"{parts[0]}.{parts[1]}.x.x"
    if ":" in ip:
        parts = ip.split(":")
        return ":".join(parts[:3]) + "::"
    return ip[:24]


def _short_ua(ua):
    u = (ua or "").lower()
    if not u:
        return "Inconnu"
    os_name = "Android" if "android" in u else "iOS" if ("iphone" in u or "ipad" in u) else "Windows" if "windows" in u else "macOS" if "mac os" in u else "Linux" if "linux" in u else "Autre"
    br = "Edge" if "edg/" in u else "Chrome" if "chrome/" in u else "Firefox" if "firefox/" in u else "Safari" if "safari/" in u else "Nav."
    return f"{br} · {os_name}"


def _req_meta(ctx):
    raw_ip = (ctx.h.headers.get("X-Forwarded-For") or "").split(",")[0].strip() or getattr(ctx.h, "client_address", ("", 0))[0]
    ua = ctx.h.headers.get("User-Agent") or ""
    return _mask_ip(raw_ip), _short_ua(ua)


def _audit(ctx, action, target_type="", target_id="", details="", actor_id=None, actor_name=""):
    try:
        ip_m, ua_s = _req_meta(ctx)
        aid = actor_id if actor_id is not None else (ctx.user["id"] if getattr(ctx, "user", None) else None)
        aname = actor_name or (ctx.user["name"] if getattr(ctx, "user", None) else "")
        ex(
            "INSERT INTO audit_logs(actor_id,actor_name,action,target_type,target_id,details,ip_mask,ua_short,created_at) VALUES(?,?,?,?,?,?,?,?,?)",
            (aid, aname, action, target_type, str(target_id or ""), details[:500], ip_m, ua_s, now()),
        )
    except Exception:
        pass


@route("GET", "/api/admin/insights", "admin")
def api_a_insights(ctx):
    days_n = 30 if ctx.query.get("range") == "30" else 14
    now_utc = datetime.datetime.now(datetime.timezone.utc)
    day_list = [(now_utc - datetime.timedelta(days=i)).strftime("%Y-%m-%d") for i in range(days_n - 1, -1, -1)]
    cutoff = day_list[0]
    pv_map = {r["d"]: r for r in q("SELECT day AS d, COUNT(DISTINCT visitor_hash) AS uv, COUNT(*) AS pv FROM page_views WHERE day>=? GROUP BY day", (cutoff,))}
    enr_map = {r["d"]: r for r in q("SELECT substr(created_at,1,10) AS d, COUNT(*) AS n, COALESCE(SUM(amount),0) AS rev FROM enrollments WHERE status='valide' AND substr(created_at,1,10)>=? GROUP BY d", (cutoff,))}
    series = []
    for d in day_list:
        p = pv_map.get(d, {})
        e = enr_map.get(d, {})
        series.append({
            "d": d,
            "uv": int(p.get("uv", 0) or 0),
            "pv": int(p.get("pv", 0) or 0),
            "enr": int(e.get("n", 0) or 0),
            "rev": int(e.get("rev", 0) or 0),
        })
    d30 = (now_utc - datetime.timedelta(days=29)).strftime("%Y-%m-%d")
    f_vis = int(q1("SELECT COUNT(DISTINCT visitor_hash) AS n FROM page_views WHERE day>=?", (d30,))["n"] or 0)
    f_cv = int(q1("SELECT COUNT(DISTINCT visitor_hash) AS n FROM page_views WHERE day>=? AND course_id IS NOT NULL", (d30,))["n"] or 0)
    f_enr = int(q1("SELECT COUNT(*) AS n FROM enrollments WHERE status='valide' AND substr(created_at,1,10)>=?", (d30,))["n"] or 0)
    methods = q("SELECT COALESCE(NULLIF(method,''),'autre') AS method, COUNT(*) AS n, COALESCE(SUM(amount),0) AS total FROM enrollments WHERE status='valide' GROUP BY method ORDER BY total DESC")
    return {
        "range": days_n,
        "series": series,
        "funnel": {"visitors": f_vis, "course_views": f_cv, "enrollments": f_enr},
        "methods": methods,
    }


@route("GET", "/api/admin/sessions", "admin")
def api_a_sessions(ctx):
    now_ts = int(time.time())
    rows = q(
        "SELECT s.token, s.user_id, s.expires, s.ip_mask, s.ua_short, s.created_at, "
        "u.name, u.email, u.role, u.status "
        "FROM sessions s JOIN users u ON u.id=s.user_id "
        "WHERE s.expires>? ORDER BY COALESCE(NULLIF(s.created_at,''), '0') DESC, s.expires DESC LIMIT 120",
        (now_ts,),
    )
    out = []
    for r in rows:
        out.append({
            "tid": r["token"][:12],
            "user_id": r["user_id"],
            "name": r["name"],
            "email": r["email"],
            "role": r["role"],
            "status": r["status"],
            "ip_mask": r["ip_mask"] or "",
            "ua_short": r["ua_short"] or "Inconnu",
            "created_at": r["created_at"] or "",
            "expires": r["expires"],
        })
    return {"sessions": out}


@route("POST", "/api/admin/sessions/revoke", "admin")
def api_a_session_revoke(ctx):
    tid = ctx.s("tid", maxlen=40).strip()
    if len(tid) < 8:
        bad("Identifiant de session invalide")
    rows = q("SELECT token, user_id FROM sessions WHERE token LIKE ?", (tid + "%",))
    if not rows:
        bad("Session introuvable", 404)
    for r in rows:
        ex("DELETE FROM sessions WHERE token=?", (r["token"],))
        _audit(ctx, "session_revoquee", "user", r["user_id"], f"Session {tid} révoquée par l'admin")
    return {"ok": True}


@route("GET", "/api/admin/audit", "admin")
def api_a_audit(ctx):
    action = ctx.query.get("action", "").strip()
    conds, args = [], []
    if action:
        conds.append("action=?")
        args.append(action)
    where = (" WHERE " + " AND ".join(conds)) if conds else ""
    rows = q(
        "SELECT id, actor_id, actor_name, action, target_type, target_id, details, ip_mask, ua_short, created_at "
        "FROM audit_logs" + where + " ORDER BY id DESC LIMIT 150",
        tuple(args),
    )
    return {"logs": rows}
"""


def patch_server_py(root, dry_run):
    p = root / "server.py"
    src = p.read_text(encoding="utf-8")
    changed = False

    # 1) Colonnes SQLite sessions
    old_sess = "  token TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, expires INTEGER NOT NULL);"
    new_sess = "  token TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, expires INTEGER NOT NULL, ip_mask TEXT DEFAULT '', ua_short TEXT DEFAULT '', created_at TEXT DEFAULT '');"
    src, c = replace_once_or_note(src, old_sess, new_sess, "server.py: colonnes SQLite ip_mask/ua_short/created_at dans sessions", "ip_mask TEXT DEFAULT")
    changed = changed or c

    # 2) Table SQLite audit_logs
    old_pv = "CREATE INDEX IF NOT EXISTS i_pv_day_path ON page_views(day, path);"
    new_pv = old_pv + "\n" + SERVER_SQLITE_AUDIT
    src, c = replace_once_or_note(src, old_pv, new_pv, "server.py: table SQLite audit_logs", "CREATE TABLE IF NOT EXISTS audit_logs")
    changed = changed or c

    # 3) Ajout audit_logs au RETURNING ID de ex()
    if '"audit_logs"' in src:
        print("  [SKIP] server.py: audit_logs déjà dans RETURNING ID")
    else:
        for old_set in ('"discussions", "staff_messages", "page_views"}', '"page_views"}'):
            if old_set in src:
                new_set = old_set[:-1] + ', "audit_logs"}'
                src = src.replace(old_set, new_set, 1)
                print("  [OK]   server.py: ajout audit_logs au RETURNING ID")
                changed = True
                break
        else:
            print("  [WARN] server.py: set RETURNING ID introuvable")

    # 4) login_response : sauvegarder ip_mask / ua_short / created_at + audit_logs
    old_login_ins = '    ex("INSERT INTO sessions(token,user_id,expires) VALUES(?,?,?)", (sha(token), uid, int(time.time()) + SESSION_DAYS * 86400))'
    new_login_ins = """    _ipm, _uas = _req_meta(ctx)
    ex("INSERT INTO sessions(token,user_id,expires,ip_mask,ua_short,created_at) VALUES(?,?,?,?,?,?)", (sha(token), uid, int(time.time()) + SESSION_DAYS * 86400, _ipm, _uas, now()))
    _u_log = q1("SELECT name, role FROM users WHERE id=?", (uid,))
    if _u_log:
        _audit(ctx, "connexion", "user", uid, f"Connexion ({_u_log['role']})", actor_id=uid, actor_name=_u_log["name"])"""
    src, c = replace_once_or_note(src, old_login_ins, new_login_ins, "server.py: journalisation des connexions et sessions", "_req_meta(ctx)")
    changed = changed or c

    # 5) Bloquer DELETE /api/admin/payments/:id en HTTP 403
    old_pay_del = """def api_a_pay_del(ctx, eid):
    eid = int(eid)
    e = q1("SELECT id FROM enrollments WHERE id=?", (eid,))
    if not e:
        bad("Paiement introuvable", 404)
    ex("DELETE FROM enrollments WHERE id=?", (eid,))
    return {"ok": True}"""
    new_pay_del = """def api_a_pay_del(ctx, eid):
    _audit(ctx, "suppression_paiement_bloquee", "enrollment", eid, "Tentative de suppression définitive bloquée")
    bad("La suppression définitive d'un paiement est interdite pour garantir la traçabilité comptable. Utilisez l'annulation avec motif.", 403)"""
    src, c = replace_once_or_note(src, old_pay_del, new_pay_del, "server.py: blocage HTTP 403 sur DELETE /api/admin/payments/:id", "suppression_paiement_bloquee")
    changed = changed or c

    # 6) Annulation tracée (decision='annule') + notification auto formateur + audit_logs
    old_pay_dec = """    d = ctx.s("decision")
    if d not in ("valide", "refuse"):
        bad("Décision inconnue")
    reason = ctx.s("note", maxlen=300) if d == "refuse" else ""
    ex("UPDATE enrollments SET status=?, reject_reason=? WHERE id=?", (d, reason, e["id"]))
    return {"ok": True}"""
    new_pay_dec = """    d = ctx.s("decision")
    if d not in ("valide", "refuse", "annule"):
        bad("Décision inconnue")
    prev_status = e["status"]
    reason = ctx.s("note", maxlen=300) if d in ("refuse", "annule") else ""
    if d == "annule" and len(reason) < 3:
        bad("Un motif d'annulation est obligatoire (3 caractères minimum).")
    ex("UPDATE enrollments SET status=?, reject_reason=? WHERE id=?", (d, reason, e["id"]))
    _audit(ctx, f"paiement_{d}", "enrollment", e["id"], f"{prev_status} -> {d} ({e['amount']} FCFA){' | Motif: ' + reason if reason else ''}")
    if d == "annule" and prev_status == "valide":
        _c = q1("SELECT title, instructor_id FROM courses WHERE id=?", (e["course_id"],))
        if _c and _c["instructor_id"]:
            _msg = f"[Notification automatique] Le paiement #{e['id']} ({e['amount']} FCFA) sur la formation « {_c['title']} » a été annulé par l'administration. Motif : {reason}"
            try:
                ex("INSERT INTO staff_messages(instructor_id,sender_id,body,created_at) VALUES(?,?,?,?)", (_c["instructor_id"], ctx.user["id"], _msg, now()))
            except Exception:
                pass
    return {"ok": True}"""
    src, c = replace_once_or_note(src, old_pay_dec, new_pay_dec, "server.py: annulation tracée + notification auto formateur", "paiement_{d}")
    changed = changed or c

    # 7) Ajout des helpers & nouvelles routes Batch 12
    if SERVER_MARKER in src:
        print("  [SKIP] server.py: routes Batch 12 déjà ajoutées")
    else:
        anchor = "# ---------------------------------------------------------------- données de démonstration"
        if anchor in src:
            src = src.replace(anchor, SERVER_HELPERS_AND_ROUTES + "\n\n" + anchor, 1)
            print("  [OK]   server.py: ajout /api/admin/insights, /api/admin/sessions, /api/admin/sessions/revoke, /api/admin/audit")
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
    if "CREATE TABLE IF NOT EXISTS audit_logs" in src:
        print("  [SKIP] supabase/schema.sql: tables Batch 12 déjà présentes")
        return False
    block = """
-- === BATCH 12 ADMIN PRO ===
CREATE TABLE IF NOT EXISTS audit_logs (
  id BIGSERIAL PRIMARY KEY,
  actor_id BIGINT REFERENCES users(id) ON DELETE SET NULL,
  actor_name TEXT DEFAULT '',
  action TEXT NOT NULL,
  target_type TEXT DEFAULT '',
  target_id TEXT DEFAULT '',
  details TEXT DEFAULT '',
  ip_mask TEXT DEFAULT '',
  ua_short TEXT DEFAULT '',
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS i_audit_created ON audit_logs(created_at DESC);
CREATE INDEX IF NOT EXISTS i_audit_actor ON audit_logs(actor_id, id DESC);
ALTER TABLE sessions ADD COLUMN IF NOT EXISTS ip_mask TEXT DEFAULT '';
ALTER TABLE sessions ADD COLUMN IF NOT EXISTS ua_short TEXT DEFAULT '';
ALTER TABLE sessions ADD COLUMN IF NOT EXISTS created_at TEXT DEFAULT '';
"""
    src = src.rstrip() + "\n" + block
    print("  [OK]   supabase/schema.sql: ajout audit_logs + colonnes sessions")
    if not dry_run:
        p.write_text(src, encoding="utf-8")
    return True


DASH_PRO_CODE = """
/* === BATCH 12 ADMIN PRO UI === */
function areaChartSVG(series, key, label, color, unit = '') {
  const W = 720, H = 200, PL = 46, PR = 14, PT = 16, PB = 28;
  const cw = W - PL - PR, ch = H - PT - PB;
  const vals = (series || []).map(r => Number(r[key] || 0));
  const max = Math.max(1, ...vals);
  const n = Math.max(1, vals.length - 1);
  const x = i => PL + (vals.length === 1 ? cw / 2 : (i / n) * cw);
  const y = v => PT + ch - (v / max) * ch;
  const pts = vals.map((v, i) => `${x(i).toFixed(1)},${y(v).toFixed(1)}`);
  const line = vals.length ? 'M' + pts.join(' L') : '';
  const area = vals.length ? `${line} L${x(vals.length - 1).toFixed(1)},${(PT + ch).toFixed(1)} L${x(0).toFixed(1)},${(PT + ch).toFixed(1)} Z` : '';
  const gid = 'g_' + key + '_' + vals.length;
  const grid = [0, 0.5, 1].map(f => {
    const gy = PT + ch * (1 - f);
    const gv = Math.round(max * f);
    return `<line x1="${PL}" y1="${gy.toFixed(1)}" x2="${W - PR}" y2="${gy.toFixed(1)}" stroke="rgba(10,42,32,.09)" stroke-dasharray="3 3"/><text x="${PL - 6}" y="${(gy + 4).toFixed(1)}" text-anchor="end" font-size="10" fill="#64748b">${num(gv)}</text>`;
  }).join('');
  const step = Math.max(1, Math.ceil((series || []).length / 7));
  const xlabels = (series || []).map((r, i) => (i % step === 0 || i === series.length - 1) ? `<text x="${x(i).toFixed(1)}" y="${H - 8}" text-anchor="middle" font-size="10" fill="#64748b">${esc((r.d || '').slice(5))}</text>` : '').join('');
  const dots = (series || []).map((r, i) => `<circle cx="${x(i).toFixed(1)}" cy="${y(vals[i]).toFixed(1)}" r="3.4" fill="${color}" stroke="#fff" stroke-width="1.5"><title>${esc(r.d)} : ${num(vals[i])}${unit ? ' ' + unit : ''}</title></circle>`).join('');
  return `<div style="overflow-x:auto"><svg viewBox="0 0 ${W} ${H}" style="width:100%;height:auto;display:block;min-width:340px" role="img" aria-label="${esc(label)}">
    <defs><linearGradient id="${gid}" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="${color}" stop-opacity=".28"/><stop offset="100%" stop-color="${color}" stop-opacity=".02"/></linearGradient></defs>
    ${grid}${area ? `<path d="${area}" fill="url(#${gid})"/>` : ''}${line ? `<path d="${line}" fill="none" stroke="${color}" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round"/>` : ''}${dots}${xlabels}
  </svg></div>`;
}

async function mountAdminProCharts(range = 14) {
  const host = document.getElementById('admin-pro-charts');
  if (!host) return;
  let data;
  try { data = await api('/admin/insights?range=' + range); }
  catch (_) { return; }
  const f = data.funnel || { visitors: 0, course_views: 0, enrollments: 0 };
  const pct = (a, b) => b ? Math.round((100 * a) / b) : 0;
  const meth = data.methods || [];
  const maxM = Math.max(1, ...meth.map(m => Number(m.total || 0)));
  host.innerHTML = `<div class="row spread mb" style="flex-wrap:wrap;gap:8px"><h2 style="margin:0;font-size:1.25rem">Courbes d'activité &amp; conversion</h2>
      <div class="row" style="gap:6px"><button type="button" class="btn sm ${range === 14 ? 'dark' : 'ghost'}" data-rng="14">14 jours</button><button type="button" class="btn sm ${range === 30 ? 'dark' : 'ghost'}" data-rng="30">30 jours</button></div></div>
    <div class="grid2 mb" style="gap:16px">
      <div class="card pad"><h3 style="margin-top:0">Visiteurs uniques</h3>${areaChartSVG(data.series, 'uv', 'Visiteurs uniques', '#0D5C46', 'visiteurs')}</div>
      <div class="card pad"><h3 style="margin-top:0">Pages vues</h3>${areaChartSVG(data.series, 'pv', 'Pages vues', '#2563EB', 'vues')}</div>
      <div class="card pad"><h3 style="margin-top:0">Inscriptions validées</h3>${areaChartSVG(data.series, 'enr', 'Inscriptions validées', '#D97706', 'inscriptions')}</div>
      <div class="card pad"><h3 style="margin-top:0">Chiffre d'affaires (FCFA)</h3>${areaChartSVG(data.series, 'rev', 'Chiffre d affaires', '#15803D', 'FCFA')}</div>
    </div>
    <div class="grid2 mb" style="gap:16px">
      <div class="card pad"><h3 style="margin-top:0">Entonnoir de conversion (30 j)</h3>
        ${[['Visiteurs uniques', f.visitors, 100, '#0D5C46'], ['Fiches cours consultées', f.course_views, pct(f.course_views, f.visitors), '#D97706'], ['Inscriptions validées', f.enrollments, pct(f.enrollments, f.visitors), '#15803D']].map(([lbl, val, p, col]) =>
          `<div style="margin:10px 0"><div class="row spread small"><span><b>${lbl}</b></span><span>${num(val)} (${p} %)</span></div><div style="height:10px;background:var(--mist);border-radius:999px;overflow:hidden;margin-top:4px"><i style="display:block;height:100%;width:${Math.max(val ? 4 : 0, Math.min(100, p))}%;background:${col};border-radius:999px"></i></div></div>`).join('')}
      </div>
      <div class="card pad"><h3 style="margin-top:0">Répartition par moyen de paiement</h3>
        ${meth.length ? meth.map(m => {
          const p = Math.round((100 * Number(m.total || 0)) / maxM);
          const lbl = METHODS[m.method] || m.method;
          return `<div style="margin:10px 0"><div class="row spread small"><span><b>${esc(lbl)}</b> (${m.n} vente(s))</span><span>${num(m.total || 0)} FCFA</span></div><div style="height:10px;background:var(--mist);border-radius:999px;overflow:hidden;margin-top:4px"><i style="display:block;height:100%;width:${Math.max(4, p)}%;background:#C8472B;border-radius:999px"></i></div></div>`;
        }).join('') : '<p class="muted">Aucune vente validée pour le moment.</p>'}
      </div>
    </div>`;
  host.querySelectorAll('[data-rng]').forEach(btn => btn.onclick = () => mountAdminProCharts(+btn.dataset.rng));
}

on(/^\\/admin\\/sessions$/, async (_, qy) => {
  if (!need('admin')) return;
  const tab = qy.tab === 'audit' ? 'audit' : 'sessions';
  const [d, { b }] = await Promise.all([api(tab === 'audit' ? '/admin/audit' : '/admin/sessions'), adminBadges()]);
  const body = tab === 'audit'
    ? (d.logs.length ? `<div class="card tablewrap"><table><tr><th>Date</th><th>Acteur</th><th>Action</th><th>Détails</th><th>IP / Appareil</th></tr>${d.logs.map(l => `<tr><td class="small">${fdate(l.created_at)}</td><td><b>${esc(l.actor_name || 'Système')}</b></td><td><span class="badge gold">${esc(l.action)}</span></td><td class="small">${esc(l.details)}${l.target_id ? ` <span class="muted">(#${esc(l.target_id)})</span>` : ''}</td><td class="small muted">${esc(l.ip_mask)}<br>${esc(l.ua_short)}</td></tr>`).join('')}</table></div>` : '<div class="card empty">Aucune entrée dans le journal d\\'activité.</div>')
    : (d.sessions.length ? `<div class="card tablewrap"><table><tr><th>Membre</th><th>Rôle</th><th>Appareil / IP</th><th>Connecté le</th><th></th></tr>${d.sessions.map(s => `<tr><td><b>${esc(s.name)}</b><div class="small muted">${esc(s.email)}</div></td><td>${esc(s.role)}</td><td class="small">${esc(s.ua_short)}<div class="muted">${esc(s.ip_mask || '—')}</div></td><td class="small">${s.created_at ? fdate(s.created_at) : 'Session existante'}</td><td><button class="btn sm red" data-rev="${esc(s.tid)}">Déconnecter</button></td></tr>`).join('')}</table></div>` : '<div class="card empty">Aucune session active.</div>');
  dashLayout('admin', 'sessions', `<h1>Sessions &amp; journal d'audit</h1>
    <p class="muted">Surveillez les connexions des membres, forcez la déconnexion d'un compte et consultez l'historique des actions sensibles.</p>
    <div class="row mb" style="gap:8px"><a class="btn sm ${tab === 'sessions' ? '' : 'ghost'}" href="#/admin/sessions">Sessions actives</a><a class="btn sm ${tab === 'audit' ? '' : 'ghost'}" href="#/admin/sessions?tab=audit">Journal d'audit</a></div>
    ${body}`, b);
  $$('[data-rev]').forEach(btn => btn.onclick = () => {
    modal(`<h3>Déconnecter cette session ?</h3><p class="muted">L'utilisateur devra se reconnecter immédiatement.</p><div class="row spread mt"><button class="btn ghost" onclick="closeModal()">Annuler</button><button class="btn red" id="okrev">Déconnecter</button></div>`);
    $('#okrev').onclick = async () => {
      closeModal();
      try { await api('/admin/sessions/revoke', { method: 'POST', body: { tid: btn.dataset.rev } }); toast('Session déconnectée', 'ok'); route(); }
      catch (x) { toast(x.message, 'err'); }
    };
  });
});

// Hook automatique de montage des courbes SVG sur #/admin après le rendu de route()
(function() {
  const _origHash = () => {
    if (location.hash === '#/admin' || location.hash === '#/admin/') {
      setTimeout(() => {
        const main = document.querySelector('.dash main') || document.querySelector('.dash > div:last-child');
        if (main && !document.getElementById('admin-pro-charts')) {
          const box = document.createElement('section');
          box.id = 'admin-pro-charts';
          box.style.margin = '20px 0';
          const firstChart = main.querySelector('.chartbox');
          if (firstChart) main.insertBefore(box, firstChart);
          else main.appendChild(box);
          mountAdminProCharts(14);
        }
      }, 180);
    }
  };
  window.addEventListener('hashchange', _origHash);
  window.addEventListener('load', () => setTimeout(_origHash, 400));
  const _obs = new MutationObserver(() => {
    if ((location.hash === '#/admin' || location.hash === '#/admin/') && !document.getElementById('admin-pro-charts')) {
      const main = document.querySelector('.dash main') || document.querySelector('.dash > div:last-child');
      if (main && main.querySelector('.kpis')) {
        const box = document.createElement('section');
        box.id = 'admin-pro-charts';
        box.style.margin = '20px 0';
        const firstChart = main.querySelector('.chartbox');
        if (firstChart) main.insertBefore(box, firstChart);
        else main.appendChild(box);
        mountAdminProCharts(14);
      }
    }
  });
  _obs.observe(document.documentElement, { childList: true, subtree: true });
})();
"""


def patch_dash_js(root, dry_run):
    p = root / "public" / "dash.js"
    src = p.read_text(encoding="utf-8")
    changed = False

    # 1) Menu admin : ajouter Sessions & Audit
    old_nav = "['discussions', 'book', 'Discussions'], ['categories', 'folder', 'Catégories']"
    new_nav = "['discussions', 'book', 'Discussions'], ['sessions', 'shield', 'Sessions & Audit'], ['categories', 'folder', 'Catégories']"
    src, c = replace_once_or_note(src, old_nav, new_nav, "dash.js: lien Sessions & Audit dans le menu admin", "['sessions', 'shield', 'Sessions & Audit']")
    changed = changed or c

    # 2) Remplacer bouton Supprimer paiement par Annuler (règle comptable)
    old_pay_btn = """<button class="btn sm red" data-pdel="${p.id}">Supprimer</button>"""
    new_pay_btn = """${p.status !== 'annule' ? `<button class="btn sm ghost" data-pcan="${p.id}:${p.status}">Annuler</button>` : ''}"""
    src, c = replace_once_or_note(src, old_pay_btn, new_pay_btn, "dash.js: remplacement Supprimer par Annuler sur #/admin/paiements", "data-pcan")
    changed = changed or c

    # 3) Ajouter filtre Annulés sur #/admin/paiements
    old_pay_flt = """['refuse', 'Refusés']"""
    new_pay_flt = """['refuse', 'Refusés'], ['annule', 'Annulés']"""
    src, c = replace_once_or_note(src, old_pay_flt, new_pay_flt, "dash.js: filtre Annulés sur #/admin/paiements", "['annule', 'Annulés']")
    changed = changed or c

    # 4) Remplacer handler data-pdel par handler data-pcan (motif obligatoire)
    old_pdel_js = """  $$('[data-pdel]').forEach(btn => btn.onclick = async () => { if (!confirm('Supprimer définitivement ce paiement / cette inscription ?')) return; try { await api('/admin/payments/' + btn.dataset.pdel, { method: 'DELETE' }); toast('Paiement supprimé', 'ok'); route(); } catch (x) { toast(x.message, 'err'); } });"""
    new_pdel_js = """  $$('[data-pcan]').forEach(btn => btn.onclick = () => {
    const [pid, pst] = btn.dataset.pcan.split(':');
    const warn = pst === 'valide' ? 'Motif obligatoire (le formateur sera notifié automatiquement)' : 'Motif d\\'annulation obligatoire';
    modalPrompt('Annuler le paiement', warn, '', async note => {
      try { await api(`/admin/payments/${pid}/decision`, { method: 'POST', body: { decision: 'annule', note } }); toast(pst === 'valide' ? 'Paiement annulé et formateur notifié' : 'Paiement annulé', 'ok'); route(); }
      catch (x) { toast(x.message, 'err'); }
    }, 'Ex. : doublon, erreur de référence ou remboursement client');
  });"""
    src, c = replace_once_or_note(src, old_pdel_js, new_pdel_js, "dash.js: handler annulation tracée (motif obligatoire)", "Annuler le paiement")
    changed = changed or c

    # 5) Ajout des courbes SVG, entonnoir, répartition moyens & vue #/admin/sessions
    if DASH_MARKER in src:
        print("  [SKIP] dash.js: module Batch 12 Admin Pro déjà ajouté")
    else:
        src = src.rstrip() + "\n" + DASH_PRO_CODE
        print("  [OK]   dash.js: ajout courbes SVG, entonnoir, moyens de paiement & vue #/admin/sessions")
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

    print(f"Application Batch 12 Admin Pro sur {root} (dry_run={args.dry_run})")
    results = [
        patch_server_py(root, args.dry_run),
        patch_schema_sql(root, args.dry_run),
        patch_dash_js(root, args.dry_run),
    ]
    print(f"Terminé — {sum(results)} fichier(s) modifié(s).")


if __name__ == "__main__":
    main()
