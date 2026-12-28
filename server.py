#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Savoir Faso Académie — plateforme de formation en ligne burkinabè.
Serveur 100 % bibliothèque standard Python (aucune installation requise) + SQLite.

Lancer :  python3 server.py        (puis ouvrir http://localhost:8000)
"""
import decimal
import html
import os, sys, json, re, sqlite3, secrets, hashlib, hmac, time, mimetypes, threading, datetime, urllib.parse, urllib.request, urllib.error
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from http.cookies import SimpleCookie

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.environ.get("BAOBAB_DATA", os.path.join(BASE, "data"))
UPLOADS = os.path.join(DATA, "uploads")
PUBLIC = os.path.join(BASE, "public")
DB_PATH = os.path.join(DATA, "baobab.db")
PORT = int(os.environ.get("PORT", "8000"))
HOST = os.environ.get("HOST", "0.0.0.0")
SECURE_COOKIE = os.environ.get("BAOBAB_HTTPS", "0") == "1" or os.environ.get("VERCEL") == "1"
SESSION_DAYS = 30
COOKIE_NAME = "__Host-bs" if SECURE_COOKIE else "bs"
SESSION_TTL_ADMIN = 45 * 60     # 45 minutes d'inactivité
SESSION_TTL_USER = 60 * 60      # 60 minutes d'inactivité


def _session_ttl(role):
    return SESSION_TTL_ADMIN if role == "admin" else SESSION_TTL_USER


def _cookie_str(value, max_age, name=None):
    cname = name or COOKIE_NAME
    return f"{cname}={value}; Path=/; HttpOnly; SameSite=Lax; Max-Age={int(max_age)}" + ("; Secure" if SECURE_COOKIE else "")


def _clear_cookies_header(h):
    h.set_cookie = _cookie_str("", 0, COOKIE_NAME)
    if COOKIE_NAME != "bs":
        h.extra_cookies = [_cookie_str("", 0, "bs")]


if not os.environ.get("SUPABASE_URL") and not os.environ.get("VERCEL"):
    os.makedirs(UPLOADS, exist_ok=True)

# ---------------------------------------------------------------- base de données
SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, email TEXT UNIQUE NOT NULL,
  phone TEXT DEFAULT '', pw_hash TEXT NOT NULL, pw_salt TEXT NOT NULL,
  role TEXT NOT NULL DEFAULT 'apprenant', status TEXT NOT NULL DEFAULT 'actif',
  bio TEXT DEFAULT '', avatar TEXT DEFAULT '', created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sessions(
  token TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, expires INTEGER NOT NULL, ip_mask TEXT DEFAULT '', ua_short TEXT DEFAULT '', created_at TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS categories(
  id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE NOT NULL, icon TEXT DEFAULT 'layers', position INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS courses(
  id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, subtitle TEXT DEFAULT '', description TEXT DEFAULT '',
  objectives TEXT DEFAULT '', category_id INTEGER NOT NULL REFERENCES categories(id),
  instructor_id INTEGER NOT NULL REFERENCES users(id), price INTEGER DEFAULT 0,
  level TEXT DEFAULT 'debutant', language TEXT DEFAULT 'Français', cover_color INTEGER DEFAULT 0,
  cover_url TEXT DEFAULT '', status TEXT DEFAULT 'brouillon', review_note TEXT DEFAULT '',
  doc_type TEXT DEFAULT 'certificat',
  created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sections(
  id INTEGER PRIMARY KEY AUTOINCREMENT, course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
  title TEXT NOT NULL, position INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS lessons(
  id INTEGER PRIMARY KEY AUTOINCREMENT, section_id INTEGER NOT NULL REFERENCES sections(id) ON DELETE CASCADE,
  title TEXT NOT NULL, type TEXT DEFAULT 'texte', content TEXT DEFAULT '', duration INTEGER DEFAULT 0,
  position INTEGER DEFAULT 0, is_preview INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS enrollments(
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE, status TEXT NOT NULL,
  amount INTEGER DEFAULT 0, commission_pct INTEGER DEFAULT 20, method TEXT DEFAULT '', reference TEXT DEFAULT '',
  reject_reason TEXT DEFAULT '', created_at TEXT NOT NULL, UNIQUE(user_id, course_id));
CREATE TABLE IF NOT EXISTS progress(
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  lesson_id INTEGER NOT NULL REFERENCES lessons(id) ON DELETE CASCADE, PRIMARY KEY(user_id, lesson_id));
CREATE TABLE IF NOT EXISTS reviews(
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
  rating INTEGER NOT NULL, comment TEXT DEFAULT '', created_at TEXT NOT NULL, PRIMARY KEY(user_id, course_id));
CREATE TABLE IF NOT EXISTS quizzes(
  course_id INTEGER PRIMARY KEY REFERENCES courses(id) ON DELETE CASCADE, pass_score INTEGER DEFAULT 70, questions TEXT DEFAULT '[]');
CREATE TABLE IF NOT EXISTS quiz_attempts(
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE, score INTEGER NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS certificates(
  code TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE, created_at TEXT NOT NULL, UNIQUE(user_id, course_id));
CREATE TABLE IF NOT EXISTS payouts(
  id INTEGER PRIMARY KEY AUTOINCREMENT, instructor_id INTEGER NOT NULL REFERENCES users(id),
  amount INTEGER NOT NULL, note TEXT DEFAULT '', created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS media(
  filename TEXT PRIMARY KEY, user_id INTEGER, original TEXT, size INTEGER, created_at TEXT);
CREATE TABLE IF NOT EXISTS media_uploads(
  filename TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  original TEXT NOT NULL, size INTEGER NOT NULL, expires INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS i_sections ON sections(course_id);
CREATE INDEX IF NOT EXISTS i_lessons ON lessons(section_id);
CREATE INDEX IF NOT EXISTS i_enr_user ON enrollments(user_id);
CREATE INDEX IF NOT EXISTS i_enr_course ON enrollments(course_id);
CREATE TABLE IF NOT EXISTS password_resets(
  token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  expires INTEGER NOT NULL, used_at TEXT DEFAULT '', created_at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS i_pr_user ON password_resets(user_id);
CREATE TABLE IF NOT EXISTS instructor_applications(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
  name TEXT NOT NULL, email TEXT NOT NULL, phone TEXT DEFAULT '',
  specialty TEXT NOT NULL, experience_years INTEGER DEFAULT 0,
  portfolio_url TEXT DEFAULT '', course_idea TEXT NOT NULL,
  motivation TEXT NOT NULL, status TEXT DEFAULT 'en_attente',
  admin_note TEXT DEFAULT '', created_at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS i_iapp_status ON instructor_applications(status);
CREATE TABLE IF NOT EXISTS page_views(
  id INTEGER PRIMARY KEY AUTOINCREMENT, day TEXT NOT NULL, path TEXT NOT NULL,
  course_id INTEGER REFERENCES courses(id) ON DELETE SET NULL,
  visitor_hash TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS i_pv_day_path ON page_views(day, path);
CREATE TABLE IF NOT EXISTS audit_logs(
  id INTEGER PRIMARY KEY AUTOINCREMENT, actor_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
  actor_name TEXT DEFAULT '', action TEXT NOT NULL, target_type TEXT DEFAULT '',
  target_id TEXT DEFAULT '', details TEXT DEFAULT '', ip_mask TEXT DEFAULT '',
  ua_short TEXT DEFAULT '', created_at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS i_audit_created ON audit_logs(created_at DESC);
CREATE TABLE IF NOT EXISTS discussions(
  id INTEGER PRIMARY KEY AUTOINCREMENT, course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
  user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  parent_id INTEGER REFERENCES discussions(id) ON DELETE CASCADE,
  body TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS staff_messages(
  id INTEGER PRIMARY KEY AUTOINCREMENT, instructor_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  sender_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  body TEXT NOT NULL, created_at TEXT NOT NULL);
"""

DEFAULT_SETTINGS = {
    "platform_name": "Savoir Faso Académie",
    "commission_pct": "20",       # part de la plateforme sur chaque vente (%)
    "mode_test": "1",             # 1 = inscriptions payantes validées automatiquement (pour tester)
    "moderation": "0",            # 0 = publication directe pour faciliter les tests
    "maintenance_mode": "0",      # 1 = site en maintenance (admin exempté)
    "maintenance_message": "Nous effectuons une courte maintenance pour améliorer votre expérience. Nous revenons très vite !",
    "new_badge_days": "14",       # durée d'affichage du badge Nouveau (0 = désactivé)
    "max_video_mb": "500",
    "pay_orange": "+226 70 00 00 00", # Numéro Orange Money officiel
    "pay_moov": "+226 60 00 00 00",   # Numéro Moov Money officiel
    "pay_wave": "",               # Numéro Wave
    "contact_email": "contact@mindgraphix.com",
    "contact_phone": "+226 70 00 00 00",
}
PUBLIC_SETTINGS = ["platform_name", "commission_pct", "mode_test", "maintenance_mode", "maintenance_message", "new_badge_days", "pay_orange", "pay_moov", "pay_wave",
                   "contact_email", "contact_phone", "max_video_mb"]

_local = threading.local()


def db():
    c = getattr(_local, "conn", None)
    if c is None:
        if os.environ.get("DATABASE_URL"):
            import psycopg
            from psycopg.rows import dict_row
            c = psycopg.connect(
                postgres_dsn(),
                row_factory=dict_row,
                connect_timeout=10,
                prepare_threshold=None,
            )
            try:
                c.execute("ALTER TABLE courses ADD COLUMN IF NOT EXISTS doc_type TEXT DEFAULT 'certificat'")
                c.commit()
            except Exception:
                pass
        else:
            c = sqlite3.connect(DB_PATH, timeout=30)
            c.row_factory = sqlite3.Row
            c.execute("PRAGMA foreign_keys=ON")
            c.execute("PRAGMA journal_mode=WAL")
        _local.conn = c
    return c


def close_db():
    c = getattr(_local, "conn", None)
    if c is not None:
        c.close()
        del _local.conn


def postgres_dsn():
    dsn = os.environ["DATABASE_URL"]
    parts = urllib.parse.urlsplit(dsn)
    if not parts.query:
        return dsn
    query = [(key, value) for key, value in urllib.parse.parse_qsl(parts.query, keep_blank_values=True)
             if key.lower() != "pgbouncer"]
    return urllib.parse.urlunsplit(parts._replace(query=urllib.parse.urlencode(query)))


def _sql(sql):
    return sql.replace("?", "%s") if os.environ.get("DATABASE_URL") else sql


def q(sql, args=()):
    return [dict(r) for r in db().execute(_sql(sql), args).fetchall()]


def q1(sql, args=()):
    r = db().execute(_sql(sql), args).fetchone()
    return dict(r) if r else None


def ex(sql, args=()):
    c = db()
    postgres = bool(os.environ.get("DATABASE_URL"))
    if postgres:
        match = re.match(r"\s*INSERT\s+INTO\s+([a-z_]+)", sql, re.I)
        if match and match.group(1).lower() in {"users", "categories", "courses", "sections", "lessons", "enrollments", "quiz_attempts", "payouts", "discussions", "staff_messages", "page_views", "audit_logs", "instructor_applications"} and "RETURNING" not in sql.upper():
            sql += " RETURNING id"
    try:
        cur = c.execute(_sql(sql), args)
        row = cur.fetchone() if postgres and "RETURNING ID" in sql.upper() else None
        c.commit()
    except Exception:
        try:
            c.rollback()
        except Exception:
            pass
        raise
    return row["id"] if row else (None if postgres else cur.lastrowid)


def now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def setting(key):
    r = q1("SELECT value FROM settings WHERE key=?", (key,))
    return r["value"] if r else DEFAULT_SETTINGS.get(key, "")


def settings_all():
    d = dict(DEFAULT_SETTINGS)
    for r in q("SELECT key,value FROM settings"):
        d[r["key"]] = r["value"]
    return d


# ---------------------------------------------------------------- sécurité
def hash_pw(pw, salt=None):
    salt = salt or secrets.token_hex(16)
    h = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt.encode(), 200_000).hex()
    return h, salt


def check_pw(pw, h, salt):
    return hmac.compare_digest(hash_pw(pw, salt)[0], h)


def sha(t):
    return hashlib.sha256(t.encode()).hexdigest()


_fail = {}
_fail_lock = threading.Lock()


def too_many_failures(key):
    with _fail_lock:
        lst = [t for t in _fail.get(key, []) if time.time() - t < 600]
        _fail[key] = lst
        return len(lst) >= 8


def add_failure(key):
    with _fail_lock:
        _fail.setdefault(key, []).append(time.time())


EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class ApiError(Exception):
    def __init__(self, status, msg):
        self.status, self.msg = status, msg


def bad(msg, status=400):
    raise ApiError(status, msg)


# ---------------------------------------------------------------- routage
ROUTES = []


def route(method, pattern, role=None):
    def deco(fn):
        ROUTES.append((method, re.compile("^" + pattern + "$"), role, fn))
        return fn
    return deco


class Ctx:
    def __init__(self, h, user, body, query):
        self.h, self.user, self.body, self.query = h, user, body, query

    def s(self, key, default="", maxlen=5000):
        v = self.body.get(key, default)
        if v is None:
            v = default
        return str(v).strip()[:maxlen]

    def i(self, key, default=0):
        try:
            return int(self.body.get(key, default))
        except (TypeError, ValueError):
            return default


def role_ok(user, role):
    if role is None:
        return True
    if not user:
        return False
    if role == "auth":
        return True
    roles = role if isinstance(role, (tuple, list)) else (role,)
    return user["role"] in roles


# ---------------------------------------------------------------- helpers métier
COURSE_SQL = """
SELECT c.*, cat.name AS category_name, cat.icon AS category_icon, u.name AS instructor_name,
 (SELECT ROUND(AVG(rating),1) FROM reviews r WHERE r.course_id=c.id) AS rating,
 (SELECT COUNT(*) FROM reviews r WHERE r.course_id=c.id) AS rating_count,
 (SELECT COUNT(*) FROM enrollments e WHERE e.course_id=c.id AND e.status='valide') AS students,
 (SELECT COUNT(*) FROM lessons l JOIN sections s ON s.id=l.section_id WHERE s.course_id=c.id) AS lessons_count,
 (SELECT COALESCE(SUM(l.duration),0) FROM lessons l JOIN sections s ON s.id=l.section_id WHERE s.course_id=c.id) AS duration
FROM courses c JOIN categories cat ON cat.id=c.category_id JOIN users u ON u.id=c.instructor_id
"""

LEVELS = ("debutant", "intermediaire", "avance", "tous")


def get_course(cid):
    return q1(COURSE_SQL + " WHERE c.id=?", (cid,))


def has_access(user, course):
    if not user:
        return False
    if user["role"] == "admin" or course["instructor_id"] == user["id"]:
        return True
    return bool(q1("SELECT 1 FROM enrollments WHERE user_id=? AND course_id=? AND status='valide'",
                   (user["id"], course["id"])))


def course_curriculum(cid, with_content=False):
    secs = q("SELECT id,title,position FROM sections WHERE course_id=? ORDER BY position,id", (cid,))
    cols = "id,section_id,title,type,duration,position,is_preview" + (",content" if with_content else "")
    for s in secs:
        s["lessons"] = q(f"SELECT {cols} FROM lessons WHERE section_id=? ORDER BY position,id", (s["id"],))
    return secs


def lesson_ids(cid):
    return [r["id"] for r in q(
        "SELECT l.id FROM lessons l JOIN sections s ON s.id=l.section_id WHERE s.course_id=? ORDER BY s.position,s.id,l.position,l.id",
        (cid,))]


def user_progress(uid, cid):
    ids = lesson_ids(cid)
    if not ids:
        return {"done": [], "total": 0, "pct": 0}
    done = [r["lesson_id"] for r in q(
        f"SELECT lesson_id FROM progress WHERE user_id=? AND lesson_id IN ({','.join('?' * len(ids))})", (uid, *ids))]
    return {"done": done, "total": len(ids), "pct": round(100 * len(done) / len(ids))}


def best_quiz_score(uid, cid):
    r = q1("SELECT MAX(score) AS s FROM quiz_attempts WHERE user_id=? AND course_id=?", (uid, cid))
    return r["s"] if r and r["s"] is not None else None


def quiz_questions(cid):
    r = q1("SELECT pass_score,questions FROM quizzes WHERE course_id=?", (cid,))
    if not r:
        return None
    try:
        qs = json.loads(r["questions"] or "[]")
    except ValueError:
        qs = []
    if not qs:
        return None
    return {"pass_score": r["pass_score"], "questions": qs}


def certificate_state(uid, cid):
    prog = user_progress(uid, cid)
    quiz = quiz_questions(cid)
    best = best_quiz_score(uid, cid)
    complete = prog["total"] > 0 and prog["pct"] == 100
    quiz_ok = (quiz is None) or (best is not None and best >= quiz["pass_score"])
    cert = q1("SELECT code,created_at FROM certificates WHERE user_id=? AND course_id=?", (uid, cid))
    return {"eligible": complete and quiz_ok, "complete": complete, "quiz_ok": quiz_ok, "certificate": cert,
            "quiz_best": best, "quiz_pass": quiz["pass_score"] if quiz else None}


def own_course(ctx, cid):
    c = get_course(cid)
    if not c:
        bad("Formation introuvable", 404)
    if ctx.user["role"] != "admin" and c["instructor_id"] != ctx.user["id"]:
        bad("Cette formation ne vous appartient pas", 403)
    return c


def _safe_url(url):
    u = (url or "").strip()
    if not u:
        return ""
    if u.startswith("/") and not u.startswith("//"):
        return u
    low = u.lower()
    if low.startswith("https://") or low.startswith("http://"):
        return u
    return ""


def clean_course_fields(ctx):
    title = ctx.s("title", maxlen=150)
    if len(title) < 5:
        bad("Le titre doit contenir au moins 5 caractères")
    cat = ctx.i("category_id")
    if not q1("SELECT 1 FROM categories WHERE id=?", (cat,)):
        bad("Choisissez une catégorie")
    price = max(0, min(ctx.i("price"), 5_000_000))
    level = ctx.s("level", "debutant")
    if level not in LEVELS:
        level = "debutant"
    return dict(title=title, subtitle=ctx.s("subtitle", maxlen=200), description=ctx.s("description", maxlen=10000),
                objectives=ctx.s("objectives", maxlen=3000), category_id=cat, price=price, level=level,
                language=ctx.s("language", "Français", 40) or "Français",
                cover_color=ctx.i("cover_color") % 8, cover_url=_safe_url(ctx.s("cover_url", maxlen=300)),
                doc_type=(ctx.s("doc_type", "certificat", 20) if ctx.s("doc_type", "certificat", 20) in ("certificat", "attestation") else "certificat"))


def earnings(instructor_id=None):
    where = "e.status='valide' AND e.amount>0"
    args = ()
    if instructor_id:
        where += " AND c.instructor_id=?"
        args = (instructor_id,)
    r = q1(f"SELECT COALESCE(SUM(e.amount),0) AS gross, COALESCE(SUM(e.amount*(100-e.commission_pct)/100),0) AS net "
           f"FROM enrollments e JOIN courses c ON c.id=e.course_id WHERE {where}", args)
    return r


def public_user(u):
    return {k: u[k] for k in ("id", "name", "email", "phone", "role", "status", "bio", "avatar", "created_at")}


# ---------------------------------------------------------------- API : général / auth
@route("GET", "/api/config")
def api_config(ctx):
    ex("INSERT INTO settings(key,value) VALUES('platform_name', 'Savoir Faso Académie') ON CONFLICT(key) DO UPDATE SET value='Savoir Faso Académie'")
    s = settings_all()
    return {"settings": {k: s[k] for k in PUBLIC_SETTINGS},
            "categories": q("SELECT c.*,(SELECT COUNT(*) FROM courses WHERE category_id=c.id AND status='publie') AS courses "
                            "FROM categories c ORDER BY position,name")}


@route("GET", "/api/home")
def api_home(ctx):
    one = lambda sql: q1(sql)["n"]
    return {"stats": {"courses": one("SELECT COUNT(*) n FROM courses WHERE status='publie'"),
                      "learners": one("SELECT COUNT(DISTINCT user_id) n FROM enrollments WHERE status='valide'"),
                      "lessons": one("SELECT COUNT(*) n FROM lessons l JOIN sections s ON s.id=l.section_id JOIN courses c ON c.id=s.course_id WHERE c.status='publie'"),
                      "certificates": one("SELECT COUNT(*) n FROM certificates")},
            "reviews": q("SELECT r.rating,r.comment,u.name,c.title FROM reviews r JOIN users u ON u.id=r.user_id "
                         "JOIN courses c ON c.id=r.course_id WHERE c.status='publie' AND length(r.comment)>=25 AND r.rating>=4 "
                         "ORDER BY r.created_at DESC LIMIT 3")}


@route("POST", "/api/auth/register")
def api_register(ctx):
    name, email, pw = ctx.s("name", maxlen=100), ctx.s("email", maxlen=150).lower(), ctx.s("password", maxlen=200)
    role = ctx.s("role", "apprenant")
    if len(name) < 3:
        bad("Entrez votre nom complet")
    if not EMAIL_RE.match(email):
        bad("Adresse e-mail invalide")
    if len(pw) < 6:
        bad("Le mot de passe doit contenir au moins 6 caractères")
    if role not in ("apprenant", "formateur"):
        role = "apprenant"
    if q1("SELECT 1 FROM users WHERE email=?", (email,)):
        bad("Un compte existe déjà avec cette adresse e-mail", 409)
    h, salt = hash_pw(pw)
    status = "actif" if role == "apprenant" else "en_attente"
    uid = ex("INSERT INTO users(name,email,phone,pw_hash,pw_salt,role,status,created_at) VALUES(?,?,?,?,?,?,?,?)",
             (name, email, ctx.s("phone", maxlen=30), h, salt, role, status, now()))
    return login_response(ctx, uid)


def login_response(ctx, uid):
    now_ts = int(time.time())
    # Supprime l'ancien cookie du navigateur (anti-fixation) et purge les sessions expirées
    old_tok = ctx.h.get_cookie(COOKIE_NAME) or ctx.h.get_cookie("bs")
    if old_tok:
        ex("DELETE FROM sessions WHERE token=?", (sha(old_tok),))
    ex("DELETE FROM sessions WHERE expires<=?", (now_ts,))
    _u_log = q1("SELECT name, role FROM users WHERE id=?", (uid,))
    ttl = _session_ttl(_u_log["role"] if _u_log else "apprenant")
    token = secrets.token_urlsafe(32)
    _ipm, _uas = _req_meta(ctx)
    ex("INSERT INTO sessions(token,user_id,expires,ip_mask,ua_short,created_at) VALUES(?,?,?,?,?,?)", (sha(token), uid, now_ts + ttl, _ipm, _uas, now()))
    if _u_log:
        _audit(ctx, "connexion", "user", uid, f"Connexion ({_u_log['role']})", actor_id=uid, actor_name=_u_log["name"])
    ctx.h.set_cookie = _cookie_str(token, ttl, COOKIE_NAME)
    if COOKIE_NAME != "bs":
        ctx.h.extra_cookies = [_cookie_str("", 0, "bs")]
    return {"user": public_user(q1("SELECT * FROM users WHERE id=?", (uid,)))}


@route("POST", "/api/auth/login")
def api_login(ctx):
    email, pw = ctx.s("email", maxlen=150).lower(), ctx.s("password", maxlen=200)
    ip = (ctx.h.headers.get("X-Forwarded-For") or "").split(",")[0].strip() or getattr(ctx.h, "client_address", ("unknown", 0))[0]
    key = ip + "|" + email
    if too_many_failures(key):
        bad("Trop de tentatives. Réessayez dans quelques minutes.", 429)
    u = q1("SELECT * FROM users WHERE email=?", (email,))
    if not u or not check_pw(pw, u["pw_hash"], u["pw_salt"]):
        add_failure(key)
        bad("E-mail ou mot de passe incorrect", 401)
    if u["status"] == "suspendu":
        bad("Ce compte est suspendu. Contactez l'administration.", 403)
    if u["role"] == "admin":
        bad("Accès administrateur réservé au portail sécurisé.", 403)
    return login_response(ctx, u["id"])



# === BATCH 17 ADMIN PORTAL & OTP ===
@route("POST", "/api/auth/admin-login")
def api_admin_login(ctx):
    email, pw = ctx.s("email", maxlen=150).lower(), ctx.s("password", maxlen=200)
    ip = (ctx.h.headers.get("X-Forwarded-For") or "").split(",")[0].strip() or getattr(ctx.h, "client_address", ("unknown", 0))[0]
    key = "admin|" + ip + "|" + email
    if too_many_failures(key):
        bad("Trop de tentatives. Réessayez dans quelques minutes.", 429)
    u = q1("SELECT * FROM users WHERE email=? AND role='admin'", (email,))
    if not u or not check_pw(pw, u["pw_hash"], u["pw_salt"]):
        add_failure(key)
        bad("Identifiants administrateur invalides.", 401)
    if u["status"] == "suspendu":
        bad("Ce compte est suspendu.", 403)
    code = f"{secrets.randbelow(1000000):06d}"
    th = sha(f"admin_otp:{u['id']}:{code}")
    exp = int(time.time()) + 300
    ex("DELETE FROM password_resets WHERE user_id=? AND used_at=''", (u["id"],))
    ex("INSERT INTO password_resets(token_hash,user_id,expires,used_at,created_at) VALUES(?,?,?,'',?)",
       (th, u["id"], exp, now()))
    brand = setting("platform_name") or "Savoir Faso Académie"
    body_html = (
        f"<div style='font-family:system-ui,sans-serif;max-width:520px;margin:0 auto;padding:24px;border:1px solid #e6e2da;border-radius:16px'>"
        f"<h2 style='color:#0A2A20;margin-top:0'>Code d'accès administrateur</h2>"
        f"<p>Voici votre code de vérification à usage unique pour vous connecter à <b>{html.escape(brand)}</b> :</p>"
        f"<div style='font-size:32px;font-weight:800;letter-spacing:8px;text-align:center;padding:16px;background:#f4f7f5;border-radius:12px;color:#0A2A20;margin:20px 0'>{code}</div>"
        f"<p style='color:#5B6A63;font-size:14px'>Ce code expire dans <b>5 minutes</b>. Si vous n'êtes pas à l'origine de cette demande, ignorez cet e-mail et changez votre mot de passe immédiatement.</p>"
        f"</div>"
    )
    ok, info = _send_brevo_email(u["email"], u["name"], f"Code admin {code} — {brand}", body_html)
    if not ok:
        bad("Impossible d'envoyer le code OTP par e-mail. Vérifiez la configuration Brevo.", 500)
    parts = u["email"].split("@", 1)
    masked = (parts[0][:2] + "***@" + parts[1]) if len(parts) == 2 else "***"
    return {"otp_required": True, "email_masked": masked}


@route("POST", "/api/auth/admin-verify")
def api_admin_verify(ctx):
    email = ctx.s("email", maxlen=150).lower()
    code = ctx.s("code", maxlen=12).replace(" ", "")
    ip = (ctx.h.headers.get("X-Forwarded-For") or "").split(",")[0].strip() or getattr(ctx.h, "client_address", ("unknown", 0))[0]
    key = "admin_otp|" + ip + "|" + email
    if too_many_failures(key):
        bad("Trop de tentatives OTP. Réessayez dans quelques minutes.", 429)
    if len(code) != 6 or not code.isdigit():
        add_failure(key)
        bad("Le code doit contenir 6 chiffres.", 400)
    u = q1("SELECT * FROM users WHERE email=? AND role='admin'", (email,))
    if not u or u["status"] == "suspendu":
        add_failure(key)
        bad("Code invalide ou expiré.", 401)
    th = sha(f"admin_otp:{u['id']}:{code}")
    row = q1("SELECT token_hash, expires, used_at FROM password_resets WHERE token_hash=? AND user_id=?", (th, u["id"]))
    if not row or row["used_at"] or int(row["expires"]) < int(time.time()):
        add_failure(key)
        bad("Code invalide ou expiré.", 401)
    ex("UPDATE password_resets SET used_at=? WHERE token_hash=?", (now(), th))
    if "log_audit" in globals():
        try:
            log_audit(u["id"], "ADMIN_LOGIN_OTP", f"Connexion admin via OTP ({ip})")
        except Exception:
            pass
    return login_response(ctx, u["id"])


@route("POST", "/api/auth/logout")
def api_logout(ctx):
    for cname in (COOKIE_NAME, "bs"):
        tok = ctx.h.get_cookie(cname)
        if tok:
            ex("DELETE FROM sessions WHERE token=?", (sha(tok),))
    _clear_cookies_header(ctx.h)
    return {"ok": True}
@route("POST", "/api/auth/logout-others", "auth")
def api_logout_others(ctx):
    tok = ctx.h.get_cookie(COOKIE_NAME) or ctx.h.get_cookie("bs")
    if tok:
        ex("DELETE FROM sessions WHERE user_id=? AND token<>?", (ctx.user["id"], sha(tok)))
    else:
        ex("DELETE FROM sessions WHERE user_id=?", (ctx.user["id"],))
    return {"ok": True}



@route("GET", "/api/me")
def api_me(ctx):
    return {"user": public_user(ctx.user) if ctx.user else None}


@route("PUT", "/api/me", "auth")
def api_me_update(ctx):
    name = ctx.s("name", maxlen=100)
    if len(name) < 3:
        bad("Entrez votre nom complet")
    ex("UPDATE users SET name=?, phone=?, bio=?, avatar=? WHERE id=?",
       (name, ctx.s("phone", maxlen=30), ctx.s("bio", maxlen=1500), ctx.s("avatar", maxlen=300), ctx.user["id"]))
    new = ctx.s("new_password", maxlen=200)
    if new:
        if not check_pw(ctx.s("old_password", maxlen=200), ctx.user["pw_hash"], ctx.user["pw_salt"]):
            bad("Ancien mot de passe incorrect")
        if len(new) < 6:
            bad("Le nouveau mot de passe doit contenir au moins 6 caractères")
        h, salt = hash_pw(new)
        ex("UPDATE users SET pw_hash=?, pw_salt=? WHERE id=?", (h, salt, ctx.user["id"]))
    return {"user": public_user(q1("SELECT * FROM users WHERE id=?", (ctx.user["id"],)))}


# ---------------------------------------------------------------- API : catalogue
@route("GET", "/api/courses")
def api_courses(ctx):
    where, args = ["c.status='publie'"], []
    qs = ctx.query.get("q", "").strip()
    if qs:
        where.append("(LOWER(c.title) LIKE LOWER(?) OR LOWER(c.subtitle) LIKE LOWER(?) OR LOWER(c.description) LIKE LOWER(?) OR LOWER(u.name) LIKE LOWER(?))")
        args += [f"%{qs}%"] * 4
    if ctx.query.get("category", "").isdigit():
        where.append("c.category_id=?")
        args.append(int(ctx.query["category"]))
    if ctx.query.get("level") in LEVELS[:3]:
        where.append("c.level=?")
        args.append(ctx.query["level"])
    price = ctx.query.get("price")
    if price == "free":
        where.append("c.price=0")
    elif price == "paid":
        where.append("c.price>0")
    order = {"populaires": "students DESC", "recents": "c.id DESC", "prix_asc": "c.price ASC",
             "prix_desc": "c.price DESC", "notes": "COALESCE(rating,0) DESC"}.get(ctx.query.get("sort"), "students DESC, c.id DESC")
    try:
        limit = min(int(ctx.query.get("limit", 60)), 100)
    except ValueError:
        limit = 60
    return {"courses": q(COURSE_SQL + " WHERE " + " AND ".join(where) + f" ORDER BY {order} LIMIT ?", (*args, limit))}


@route("GET", r"/api/courses/(\d+)")
def api_course(ctx, cid):
    c = get_course(int(cid))
    if not c:
        bad("Formation introuvable", 404)
    is_owner = bool(ctx.user and (ctx.user["role"] == "admin" or ctx.user["id"] == c["instructor_id"]))
    if c["status"] != "publie" and not is_owner:
        bad("Formation introuvable", 404)
    c["sections"] = course_curriculum(c["id"])
    inst = q1("SELECT id,name,bio,avatar FROM users WHERE id=?", (c["instructor_id"],))
    inst["courses"] = q1("SELECT COUNT(*) n FROM courses WHERE instructor_id=? AND status='publie'", (inst["id"],))["n"]
    inst["students"] = q1("SELECT COUNT(*) n FROM enrollments e JOIN courses c ON c.id=e.course_id "
                          "WHERE c.instructor_id=? AND e.status='valide'", (inst["id"],))["n"]
    c["instructor"] = inst
    c["reviews"] = q("SELECT r.rating,r.comment,r.created_at,u.name FROM reviews r JOIN users u ON u.id=r.user_id "
                     "WHERE r.course_id=? ORDER BY r.created_at DESC LIMIT 30", (c["id"],))
    enr = q1("SELECT status,method,reference FROM enrollments WHERE user_id=? AND course_id=?", (ctx.user["id"], c["id"])) if ctx.user else None
    c["enrollment"] = enr
    c["is_owner"] = is_owner
    c["has_quiz"] = quiz_questions(c["id"]) is not None
    c["has_access"] = has_access(ctx.user, c)
    return c


@route("POST", r"/api/courses/(\d+)/enroll", "auth")
def api_enroll(ctx, cid):
    c = get_course(int(cid))
    if not c or c["status"] != "publie":
        bad("Formation indisponible", 404)
    if c["instructor_id"] == ctx.user["id"]:
        bad("Vous êtes le formateur de cette formation")
    old = q1("SELECT * FROM enrollments WHERE user_id=? AND course_id=?", (ctx.user["id"], c["id"]))
    if old and old["status"] in ("valide", "en_attente"):
        bad("Vous êtes déjà inscrit(e) ou votre paiement est en cours de vérification")
    commission = int(setting("commission_pct") or 20)
    method, ref = ctx.s("method", maxlen=30), ctx.s("reference", maxlen=60)
    if c["price"] == 0:
        status, method, ref = "valide", "gratuit", ""
    elif setting("mode_test") == "1":
        status, method = "valide", method or "test"
    else:
        if method not in ("orange", "moov", "wave"):
            bad("Choisissez un moyen de paiement")
        ref = ref.strip()
        if len(ref) < 4:
            bad("Saisissez la référence de la transaction reçue par SMS")
        dup = q1(
            "SELECT id FROM enrollments WHERE UPPER(TRIM(reference))=UPPER(?) AND status IN ('en_attente','valide')"
            + (" AND id<>?" if old else ""),
            (ref, old["id"]) if old else (ref,),
        )
        if dup:
            bad("Cette référence de transaction a déjà été utilisée. Vérifiez le SMS ou contactez le support.")
        status = "en_attente"
    if old:
        ex("UPDATE enrollments SET status=?,amount=?,commission_pct=?,method=?,reference=?,created_at=? WHERE id=?",
           (status, c["price"], commission, method, ref, now(), old["id"]))
    else:
        ex("INSERT INTO enrollments(user_id,course_id,status,amount,commission_pct,method,reference,created_at) VALUES(?,?,?,?,?,?,?,?)",
           (ctx.user["id"], c["id"], status, c["price"], commission, method, ref, now()))
    return {"status": status}


@route("GET", "/api/my/enrollments", "auth")
def api_my_enrollments(ctx):
    rows = q("SELECT e.id AS enrollment_id,e.status AS enrollment_status,e.method,e.amount,e.created_at AS enrolled_at,"
             "c.id AS course_id FROM enrollments e JOIN courses c ON c.id=e.course_id WHERE e.user_id=? ORDER BY e.id DESC", (ctx.user["id"],))
    out = []
    for r in rows:
        c = get_course(r["course_id"])
        c.update(enrollment_status=r["enrollment_status"], enrolled_at=r["enrolled_at"], method=r["method"], paid=r["amount"])
        if r["enrollment_status"] == "valide":
            p = user_progress(ctx.user["id"], c["id"])
            c["progress"] = p["pct"]
            c["cert"] = certificate_state(ctx.user["id"], c["id"])["certificate"]
        out.append(c)
    return {"courses": out}


# ---------------------------------------------------------------- API : apprentissage
@route("GET", r"/api/learn/(\d+)", "auth")
def api_learn(ctx, cid):
    c = get_course(int(cid))
    if not c:
        bad("Formation introuvable", 404)
    if not has_access(ctx.user, c):
        bad("Vous n'avez pas accès à cette formation", 403)
    c["sections"] = course_curriculum(c["id"], with_content=True)
    c["progress"] = user_progress(ctx.user["id"], c["id"])
    c["cert"] = certificate_state(ctx.user["id"], c["id"])
    c["has_quiz"] = quiz_questions(c["id"]) is not None
    c["my_review"] = q1("SELECT rating,comment FROM reviews WHERE user_id=? AND course_id=?", (ctx.user["id"], c["id"]))
    return c


@route("GET", r"/api/lessons/(\d+)")
def api_lesson(ctx, lid):
    l = q1("SELECT l.*,s.course_id FROM lessons l JOIN sections s ON s.id=l.section_id WHERE l.id=?", (int(lid),))
    if not l:
        bad("Leçon introuvable", 404)
    c = get_course(l["course_id"])
    if not l["is_preview"] and not has_access(ctx.user, c):
        bad("Accès réservé aux inscrits", 403)
    if c["status"] != "publie" and not has_access(ctx.user, c):
        bad("Leçon introuvable", 404)
    return l


@route("POST", r"/api/lessons/(\d+)/complete", "auth")
def api_complete(ctx, lid):
    l = q1("SELECT l.id,s.course_id FROM lessons l JOIN sections s ON s.id=l.section_id WHERE l.id=?", (int(lid),))
    if not l:
        bad("Leçon introuvable", 404)
    c = get_course(l["course_id"])
    if not has_access(ctx.user, c):
        bad("Accès refusé", 403)
    if ctx.body.get("done", True):
        ex("INSERT INTO progress(user_id,lesson_id) VALUES(?,?) ON CONFLICT DO NOTHING", (ctx.user["id"], l["id"]))
    else:
        ex("DELETE FROM progress WHERE user_id=? AND lesson_id=?", (ctx.user["id"], l["id"]))
    return {"progress": user_progress(ctx.user["id"], c["id"]), "cert": certificate_state(ctx.user["id"], c["id"])}


@route("POST", r"/api/courses/(\d+)/reviews", "auth")
def api_review(ctx, cid):
    c = get_course(int(cid))
    if not c or not has_access(ctx.user, c) or c["instructor_id"] == ctx.user["id"]:
        bad("Seuls les apprenants inscrits peuvent noter cette formation", 403)
    rating = ctx.i("rating")
    if not 1 <= rating <= 5:
        bad("Note invalide (1 à 5)")
    ex("INSERT INTO reviews(user_id,course_id,rating,comment,created_at) VALUES(?,?,?,?,?) "
       "ON CONFLICT(user_id,course_id) DO UPDATE SET rating=excluded.rating, comment=excluded.comment",
       (ctx.user["id"], c["id"], rating, ctx.s("comment", maxlen=1000), now()))
    return {"ok": True}


@route("GET", r"/api/courses/(\d+)/quiz", "auth")
def api_quiz(ctx, cid):
    c = get_course(int(cid))
    if not c or not has_access(ctx.user, c):
        bad("Accès refusé", 403)
    qz = quiz_questions(c["id"])
    if not qz:
        bad("Cette formation n'a pas de quiz", 404)
    return {"pass_score": qz["pass_score"], "best": best_quiz_score(ctx.user["id"], c["id"]),
            "questions": [{"q": x["q"], "options": x["options"]} for x in qz["questions"]]}


@route("POST", r"/api/courses/(\d+)/quiz", "auth")
def api_quiz_submit(ctx, cid):
    c = get_course(int(cid))
    if not c or not has_access(ctx.user, c):
        bad("Accès refusé", 403)
    qz = quiz_questions(c["id"])
    if not qz:
        bad("Cette formation n'a pas de quiz", 404)
    answers = ctx.body.get("answers") or []
    results, good = [], 0
    for idx, qu in enumerate(qz["questions"]):
        a = answers[idx] if idx < len(answers) else None
        ok = a == qu["answer"]
        good += ok
        results.append({"correct": ok, "answer": qu["answer"], "explanation": qu.get("explanation", "")})
    score = round(100 * good / len(qz["questions"]))
    ex("INSERT INTO quiz_attempts(user_id,course_id,score,created_at) VALUES(?,?,?,?)", (ctx.user["id"], c["id"], score, now()))
    return {"score": score, "passed": score >= qz["pass_score"], "pass_score": qz["pass_score"], "results": results,
            "cert": certificate_state(ctx.user["id"], c["id"])}


@route("POST", r"/api/courses/(\d+)/certificate", "auth")
def api_make_cert(ctx, cid):
    c = get_course(int(cid))
    if not c or not has_access(ctx.user, c):
        bad("Accès refusé", 403)
    st = certificate_state(ctx.user["id"], c["id"])
    if not st["eligible"]:
        bad("Terminez toutes les leçons (et réussissez le quiz) pour obtenir votre certificat")
    if not st["certificate"]:
        code = "BA-" + secrets.token_hex(4).upper() + "-" + str(c["id"])
        ex("INSERT INTO certificates(code,user_id,course_id,created_at) VALUES(?,?,?,?)", (code, ctx.user["id"], c["id"], now()))
    return {"cert": certificate_state(ctx.user["id"], c["id"])["certificate"]}


@route("GET", r"/api/certificates/([A-Za-z0-9\-]+)")
def api_cert(ctx, code):
    r = q1("SELECT ce.code,ce.created_at,u.name AS learner,c.title,c.level,c.doc_type,i.name AS instructor,"
           "(SELECT COALESCE(SUM(l.duration),0) FROM lessons l JOIN sections s ON s.id=l.section_id WHERE s.course_id=c.id) AS duration "
           "FROM certificates ce JOIN users u ON u.id=ce.user_id JOIN courses c ON c.id=ce.course_id "
           "JOIN users i ON i.id=c.instructor_id WHERE ce.code=?", (code.upper(),))
    if not r:
        bad("Certificat introuvable — code invalide", 404)
    return r



# === BATCH 18 INSTRUCTOR APPLICATIONS ===
@route("POST", "/api/instructor-applications")
def api_iapp_create(ctx):
    u = ctx.user
    name = (ctx.s("name", maxlen=120) or (u["name"] if u else "")).strip()
    email = (ctx.s("email", maxlen=150) or (u["email"] if u else "")).strip().lower()
    phone = ctx.s("phone", maxlen=40)
    specialty = ctx.s("specialty", maxlen=120)
    exp = max(0, min(60, ctx.i("experience_years")))
    portfolio = _safe_url(ctx.s("portfolio_url", maxlen=300))
    course_idea = ctx.s("course_idea", maxlen=300)
    motivation = ctx.s("motivation", maxlen=2000)
    if len(name) < 2 or "@" not in email or len(specialty) < 2 or len(course_idea) < 5 or len(motivation) < 10:
        bad("Veuillez remplir tous les champs obligatoires (nom, e-mail, spécialité, idée de cours et motivation).")
    if q1("SELECT 1 FROM instructor_applications WHERE email=? AND status='en_attente'", (email,)):
        bad("Une candidature est déjà en attente de validation pour cet e-mail.")
    aid = ex(
        "INSERT INTO instructor_applications(user_id,name,email,phone,specialty,experience_years,portfolio_url,course_idea,motivation,status,admin_note,created_at) "
        "VALUES(?,?,?,?,?,?,?,?,?,'en_attente','',?)",
        (u["id"] if u else None, name, email, phone, specialty, exp, portfolio, course_idea, motivation, now()),
    )
    return {"id": aid, "status": "en_attente"}


@route("GET", "/api/admin/instructor-applications", "admin")
def api_a_iapp_list(ctx):
    return {"applications": q("SELECT * FROM instructor_applications ORDER BY CASE WHEN status='en_attente' THEN 0 ELSE 1 END, id DESC LIMIT 200")}


@route("POST", r"/api/admin/instructor-applications/(\d+)/decide", "admin")
def api_a_iapp_decide(ctx, aid):
    a = q1("SELECT * FROM instructor_applications WHERE id=?", (int(aid),))
    if not a:
        bad("Candidature introuvable", 404)
    action = ctx.s("action", maxlen=20)
    note = ctx.s("note", maxlen=500)
    if action not in ("approuver", "refuser"):
        bad("Action invalide")
    new_status = "approuve" if action == "approuver" else "refuse"
    ex("UPDATE instructor_applications SET status=?, admin_note=? WHERE id=?", (new_status, note, a["id"]))
    promoted = False
    if new_status == "approuve":
        target = q1("SELECT id, role FROM users WHERE id=?", (a["user_id"],)) if a["user_id"] else None
        if not target:
            target = q1("SELECT id, role FROM users WHERE email=?", (a["email"].lower(),))
        if target and target["role"] == "apprenant":
            ex("UPDATE users SET role='formateur' WHERE id=?", (target["id"],))
            promoted = True
    return {"ok": True, "status": new_status, "promoted": promoted}


# ---------------------------------------------------------------- API : formateur
@route("GET", "/api/instructor/stats", ("formateur", "admin"))
def api_i_stats(ctx):
    uid = ctx.user["id"]
    e = earnings(uid)
    paid = q1("SELECT COALESCE(SUM(amount),0) n FROM payouts WHERE instructor_id=?", (uid,))["n"]
    courses = q("SELECT c.id,c.title,c.status,c.price,"
                "(SELECT COUNT(*) FROM enrollments WHERE course_id=c.id AND status='valide') AS students,"
                "(SELECT COALESCE(SUM(amount*(100-commission_pct)/100),0) FROM enrollments WHERE course_id=c.id AND status='valide') AS net "
                "FROM courses c WHERE c.instructor_id=? ORDER BY c.id DESC", (uid,))
    return {"students": q1("SELECT COUNT(DISTINCT e.user_id) n FROM enrollments e JOIN courses c ON c.id=e.course_id "
                           "WHERE c.instructor_id=? AND e.status='valide'", (uid,))["n"],
            "gross": e["gross"], "net": e["net"], "paid": paid, "balance": e["net"] - paid, "courses": courses,
            "payouts": q("SELECT amount,note,created_at FROM payouts WHERE instructor_id=? ORDER BY id DESC LIMIT 20", (uid,))}


@route("GET", "/api/instructor/courses", ("formateur", "admin"))
def api_i_courses(ctx):
    return {"courses": q(COURSE_SQL + " WHERE c.instructor_id=? ORDER BY c.id DESC", (ctx.user["id"],))}


@route("POST", "/api/instructor/courses", ("formateur", "admin"))
def api_i_create(ctx):
    f = clean_course_fields(ctx)
    cid = ex("INSERT INTO courses(title,subtitle,description,objectives,category_id,instructor_id,price,level,language,cover_color,cover_url,doc_type,status,created_at,updated_at)"
             " VALUES(?,?,?,?,?,?,?,?,?,?,?,?,'brouillon',?,?)",
             (f["title"], f["subtitle"], f["description"], f["objectives"], f["category_id"], ctx.user["id"], f["price"],
              f["level"], f["language"], f["cover_color"], f["cover_url"], f["doc_type"], now(), now()))
    return {"id": cid}


@route("GET", r"/api/instructor/courses/(\d+)", ("formateur", "admin"))
def api_i_get(ctx, cid):
    c = own_course(ctx, int(cid))
    c["sections"] = course_curriculum(c["id"], with_content=True)
    qz = q1("SELECT pass_score,questions FROM quizzes WHERE course_id=?", (c["id"],))
    c["quiz"] = {"pass_score": qz["pass_score"], "questions": json.loads(qz["questions"] or "[]")} if qz else {"pass_score": 70, "questions": []}
    return c


@route("PUT", r"/api/instructor/courses/(\d+)", ("formateur", "admin"))
def api_i_update(ctx, cid):
    c = own_course(ctx, int(cid))
    f = clean_course_fields(ctx)
    ex("UPDATE courses SET title=?,subtitle=?,description=?,objectives=?,category_id=?,price=?,level=?,language=?,cover_color=?,cover_url=?,doc_type=?,updated_at=? WHERE id=?",
       (f["title"], f["subtitle"], f["description"], f["objectives"], f["category_id"], f["price"], f["level"], f["language"],
        f["cover_color"], f["cover_url"], f["doc_type"], now(), c["id"]))
    return {"ok": True}


@route("DELETE", r"/api/instructor/courses/(\d+)", ("formateur", "admin"))
def api_i_delete(ctx, cid):
    c = own_course(ctx, int(cid))
    if q1("SELECT 1 FROM enrollments WHERE course_id=? AND status IN ('valide','en_attente')", (c["id"],)):
        bad("Suppression impossible : des apprenants sont inscrits. Repassez la formation en brouillon pour la retirer du catalogue.")
    ex("DELETE FROM courses WHERE id=?", (c["id"],))
    return {"ok": True}


@route("POST", r"/api/instructor/courses/(\d+)/submit", ("formateur", "admin"))
def api_i_submit(ctx, cid):
    c = own_course(ctx, int(cid))
    if ctx.user["role"] == "formateur" and ctx.user["status"] != "actif":
        bad("Votre compte formateur doit d'abord être validé par l'administration", 403)
    if c["lessons_count"] < 1:
        bad("Ajoutez au moins une leçon avant de soumettre la formation")
    if len(c["description"]) < 30:
        bad("Rédigez une description (au moins 30 caractères) avant de soumettre la formation")
    status = "publie" if (setting("moderation") != "1" or ctx.user["role"] == "admin") else "en_attente"
    ex("UPDATE courses SET status=?,review_note='',updated_at=? WHERE id=?", (status, now(), c["id"]))
    return {"status": status}


@route("POST", r"/api/instructor/courses/(\d+)/unpublish", ("formateur", "admin"))
def api_i_unpublish(ctx, cid):
    c = own_course(ctx, int(cid))
    ex("UPDATE courses SET status='brouillon',updated_at=? WHERE id=?", (now(), c["id"]))
    return {"ok": True}


@route("PUT", r"/api/instructor/courses/(\d+)/quiz", ("formateur", "admin"))
def api_i_quiz(ctx, cid):
    c = own_course(ctx, int(cid))
    clean = []
    for x in ctx.body.get("questions") or []:
        text = str(x.get("q", "")).strip()[:500]
        opts = [str(o).strip()[:300] for o in (x.get("options") or []) if str(o).strip()]
        ans = x.get("answer")
        if not text:
            continue
        if len(opts) < 2:
            bad(f"La question « {text[:40]} » doit avoir au moins 2 réponses possibles")
        if not isinstance(ans, int) or not 0 <= ans < len(opts):
            bad(f"Indiquez la bonne réponse pour « {text[:40]} »")
        clean.append({"q": text, "options": opts, "answer": ans, "explanation": str(x.get("explanation", "")).strip()[:500]})
    ps = max(1, min(ctx.i("pass_score", 70), 100))
    ex("INSERT INTO quizzes(course_id,pass_score,questions) VALUES(?,?,?) ON CONFLICT(course_id) DO UPDATE SET pass_score=excluded.pass_score,questions=excluded.questions",
       (c["id"], ps, json.dumps(clean, ensure_ascii=False)))
    return {"count": len(clean)}


@route("POST", r"/api/instructor/courses/(\d+)/sections", ("formateur", "admin"))
def api_i_add_section(ctx, cid):
    c = own_course(ctx, int(cid))
    title = ctx.s("title", maxlen=150)
    if not title:
        bad("Donnez un titre à la section")
    pos = q1("SELECT COALESCE(MAX(position),0)+1 n FROM sections WHERE course_id=?", (c["id"],))["n"]
    return {"id": ex("INSERT INTO sections(course_id,title,position) VALUES(?,?,?)", (c["id"], title, pos))}


def own_section(ctx, sid):
    s = q1("SELECT * FROM sections WHERE id=?", (sid,))
    if not s:
        bad("Section introuvable", 404)
    own_course(ctx, s["course_id"])
    return s


def own_lesson(ctx, lid):
    l = q1("SELECT l.*,s.course_id FROM lessons l JOIN sections s ON s.id=l.section_id WHERE l.id=?", (lid,))
    if not l:
        bad("Leçon introuvable", 404)
    own_course(ctx, l["course_id"])
    return l


@route("PUT", r"/api/instructor/sections/(\d+)", ("formateur", "admin"))
def api_i_section_upd(ctx, sid):
    s = own_section(ctx, int(sid))
    title = ctx.s("title", maxlen=150)
    if not title:
        bad("Donnez un titre à la section")
    ex("UPDATE sections SET title=? WHERE id=?", (title, s["id"]))
    return {"ok": True}


@route("DELETE", r"/api/instructor/sections/(\d+)", ("formateur", "admin"))
def api_i_section_del(ctx, sid):
    s = own_section(ctx, int(sid))
    ex("DELETE FROM sections WHERE id=?", (s["id"],))
    return {"ok": True}


def clean_lesson(ctx):
    title = ctx.s("title", maxlen=150)
    if not title:
        bad("Donnez un titre à la leçon")
    typ = ctx.s("type", "texte")
    if typ not in ("texte", "video", "document"):
        typ = "texte"
    content = ctx.s("content", maxlen=60000)
    if typ in ("video", "document") and content and not (content.startswith("/media/") or content.startswith("http")):
        bad("Le lien doit commencer par http ou provenir d'un fichier téléversé")
    return title, typ, content, max(0, min(ctx.i("duration"), 1000)), 1 if ctx.body.get("is_preview") else 0


@route("POST", r"/api/instructor/sections/(\d+)/lessons", ("formateur", "admin"))
def api_i_lesson_add(ctx, sid):
    s = own_section(ctx, int(sid))
    title, typ, content, dur, prev = clean_lesson(ctx)
    pos = q1("SELECT COALESCE(MAX(position),0)+1 n FROM lessons WHERE section_id=?", (s["id"],))["n"]
    return {"id": ex("INSERT INTO lessons(section_id,title,type,content,duration,position,is_preview) VALUES(?,?,?,?,?,?,?)",
                     (s["id"], title, typ, content, dur, pos, prev))}


@route("PUT", r"/api/instructor/lessons/(\d+)", ("formateur", "admin"))
def api_i_lesson_upd(ctx, lid):
    l = own_lesson(ctx, int(lid))
    title, typ, content, dur, prev = clean_lesson(ctx)
    ex("UPDATE lessons SET title=?,type=?,content=?,duration=?,is_preview=? WHERE id=?", (title, typ, content, dur, prev, l["id"]))
    return {"ok": True}


@route("DELETE", r"/api/instructor/lessons/(\d+)", ("formateur", "admin"))
def api_i_lesson_del(ctx, lid):
    l = own_lesson(ctx, int(lid))
    ex("DELETE FROM lessons WHERE id=?", (l["id"],))
    return {"ok": True}


@route("POST", "/api/instructor/move", ("formateur", "admin"))
def api_i_move(ctx):
    kind, _id, d = ctx.s("kind"), ctx.i("id"), -1 if ctx.i("dir") < 0 else 1
    if kind == "section":
        s = own_section(ctx, _id)
        sibs = q("SELECT id FROM sections WHERE course_id=? ORDER BY position,id", (s["course_id"],))
        table = "sections"
    elif kind == "lesson":
        l = own_lesson(ctx, _id)
        sibs = q("SELECT id FROM lessons WHERE section_id=? ORDER BY position,id", (l["section_id"],))
        table = "lessons"
    else:
        bad("Type inconnu")
    ids = [r["id"] for r in sibs]
    i = ids.index(_id)
    j = i + d
    if 0 <= j < len(ids):
        ids[i], ids[j] = ids[j], ids[i]
    for pos, rid in enumerate(ids, 1):
        ex(f"UPDATE {table} SET position=? WHERE id=?", (pos, rid))
    return {"ok": True}


@route("GET", r"/api/instructor/courses/(\d+)/students", ("formateur", "admin"))
def api_i_students(ctx, cid):
    c = own_course(ctx, int(cid))
    rows = q("SELECT u.id,u.name,u.email,u.phone,e.created_at,e.amount FROM enrollments e JOIN users u ON u.id=e.user_id "
             "WHERE e.course_id=? AND e.status='valide' ORDER BY e.id DESC", (c["id"],))
    for r in rows:
        r["progress"] = user_progress(r["id"], c["id"])["pct"]
    return {"students": rows}


# ---------------------------------------------------------------- API : téléversement & médias
EXT = {"image": {"jpg", "jpeg", "png", "webp", "gif"}, "video": {"mp4", "webm", "mov", "m4v"},
       "document": {"pdf", "doc", "docx", "ppt", "pptx", "xls", "xlsx", "zip", "txt"}}


def storage_api(path, method="POST", payload=None):
    base = os.environ["SUPABASE_URL"].rstrip("/")
    key = os.environ["SUPABASE_SERVICE_ROLE_KEY"]
    body = json.dumps(payload).encode() if payload is not None else None
    headers = {"apikey": key, "Authorization": "Bearer " + key}
    if body is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(base + "/storage/v1/" + path.lstrip("/"), data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            data = response.read()
        return json.loads(data) if data else {}
    except urllib.error.HTTPError as error:
        raise RuntimeError(f"Supabase Storage returned HTTP {error.code}") from error


def signed_storage_url(path):
    result = storage_api(path, payload={"expiresIn": 3600})
    signed = result.get("signedURL")
    if not signed:
        raise RuntimeError("Supabase Storage did not return a signed URL")
    base = os.environ["SUPABASE_URL"].rstrip("/")
    if signed.startswith("/storage/v1/"):
        return base + signed
    if signed.startswith("/"):
        return base + "/storage/v1" + signed
    return base + "/storage/v1/" + signed.lstrip("/")


def storage_object_size(bucket, filename):
    rows = storage_api("object/list/" + bucket, payload={"prefix": filename, "limit": 1})
    for row in rows:
        if row.get("name") == filename:
            metadata = row.get("metadata") or {}
            try:
                return int(metadata["size"])
            except (KeyError, TypeError, ValueError):
                break
    raise RuntimeError("Supabase Storage did not return the uploaded file size")


@route("POST", "/api/upload", ("formateur", "admin"))
def api_upload(ctx):
    kind = ctx.query.get("kind", "document")
    if kind not in EXT:
        bad("Type de fichier inconnu")
    orig = os.path.basename(ctx.query.get("name", "fichier"))[:120]
    ext = orig.rsplit(".", 1)[-1].lower() if "." in orig else ""
    if ext not in EXT[kind]:
        bad("Format non accepté (" + ", ".join(sorted(EXT[kind])) + ")")
    limit = (8 if kind == "image" else int(setting("max_video_mb") or 500)) * 1024 * 1024
    if os.environ.get("SUPABASE_URL") and os.environ.get("SUPABASE_SERVICE_ROLE_KEY"):
        limit = min(limit, 500 * 1024 * 1024)
        if ctx.query.get("complete"):
            fname = ctx.query["complete"]
            pending = q1("SELECT * FROM media_uploads WHERE filename=? AND user_id=? AND expires>?",
                         (fname, ctx.user["id"], int(time.time())))
            if not pending or pending["size"] > limit:
                bad("Téléversement expiré ou introuvable", 404)
            bucket = urllib.parse.quote(os.environ.get("SUPABASE_STORAGE_BUCKET", "baobab-media"), safe="")
            actual_size = storage_object_size(bucket, fname)
            if actual_size != pending["size"] or actual_size > limit:
                storage_api("object/" + bucket + "/" + urllib.parse.quote(fname, safe=""), method="DELETE")
                ex("DELETE FROM media_uploads WHERE filename=? AND user_id=?", (fname, ctx.user["id"]))
                bad("La taille du fichier téléversé ne correspond pas", 400)
            ex("INSERT INTO media(filename,user_id,original,size,created_at) VALUES(?,?,?,?,?)",
               (fname, ctx.user["id"], pending["original"], pending["size"], now()))
            ex("DELETE FROM media_uploads WHERE filename=? AND user_id=?", (fname, ctx.user["id"]))
            return {"url": "/media/" + fname, "name": pending["original"], "size": pending["size"]}
        try:
            length = int(ctx.query.get("size", "0"))
        except ValueError:
            bad("Taille de fichier invalide")
        if length <= 0 or length > limit:
            bad(f"Fichier vide ou trop volumineux (maximum {limit // 1048576} Mo)")
        prefix = "pub_" if kind == "image" else "lec_"
        fname = prefix + secrets.token_hex(10) + "." + ext
        expires = int(time.time()) + 900
        ex("INSERT INTO media_uploads(filename,user_id,original,size,expires) VALUES(?,?,?,?,?)",
           (fname, ctx.user["id"], orig, length, expires))
        bucket = urllib.parse.quote(os.environ.get("SUPABASE_STORAGE_BUCKET", "baobab-media"), safe="")
        path = f"object/upload/sign/{bucket}/{urllib.parse.quote(fname, safe='')}"
        result = storage_api(path, payload={})
        token = result.get("token")
        if not token:
            raise RuntimeError("Supabase Storage did not return an upload token")
        upload_url = (os.environ["SUPABASE_URL"].rstrip("/") + "/storage/v1/" + path
                      + "?token=" + urllib.parse.quote(token, safe=""))
        return {"directUpload": True, "uploadUrl": upload_url, "filename": fname,
                "url": "/media/" + fname, "name": orig, "size": length}
    if os.environ.get("VERCEL") == "1":
        bad("Téléversement direct désactivé sur cet hébergement. Choisissez une couleur ou collez un lien d'image (https://… ou /covers/…).", 400)
    if ctx.query.get("size"):
        return {"directUpload": False}
    os.makedirs(UPLOADS, exist_ok=True)
    length = int(ctx.h.headers.get("Content-Length") or 0)
    if length <= 0:
        bad("Fichier vide")
    if length > limit:
        bad(f"Fichier trop volumineux (maximum {limit // 1048576} Mo)")
    prefix = "pub_" if kind == "image" else "lec_"
    fname = prefix + secrets.token_hex(10) + "." + ext
    path = os.path.join(UPLOADS, fname)
    left = length
    with open(path, "wb") as f:
        while left > 0:
            chunk = ctx.h.rfile.read(min(1 << 20, left))
            if not chunk:
                break
            f.write(chunk)
            left -= len(chunk)
    if left > 0:
        os.remove(path)
        bad("Envoi interrompu, réessayez")
    ex("INSERT INTO media(filename,user_id,original,size,created_at) VALUES(?,?,?,?,?)", (fname, ctx.user["id"], orig, length, now()))
    return {"url": "/media/" + fname, "name": orig, "size": length}


def media_allowed(user, fname):
    if fname.startswith("pub_"):
        return True
    if not user:
        return False
    if user["role"] == "admin":
        return True
    m = q1("SELECT user_id FROM media WHERE filename=?", (fname,))
    if m and m["user_id"] == user["id"]:
        return True
    url = "/media/" + fname
    rows = q("SELECT l.is_preview,s.course_id FROM lessons l JOIN sections s ON s.id=l.section_id WHERE l.content=?", (url,))
    for r in rows:
        if r["is_preview"]:
            return True
        if q1("SELECT 1 FROM enrollments WHERE user_id=? AND course_id=? AND status='valide'", (user["id"], r["course_id"])):
            return True
    return False




# === BATCH 20 VPS MEDIA SIGNED UPLOAD ===
@route("POST", "/api/upload/vps-sign", ("formateur", "admin"))
def api_upload_vps_sign(ctx):
    base = os.environ.get("MEDIA_UPLOAD_BASE", "").strip().rstrip("/")
    secret = os.environ.get("MEDIA_UPLOAD_SECRET", "").strip()
    if not base or not secret:
        bad("Serveur média VPS non configuré (MEDIA_UPLOAD_BASE / MEDIA_UPLOAD_SECRET).", 400)
    kind = ctx.s("kind", maxlen=20).lower()
    name = os.path.basename(ctx.s("name", maxlen=120)) or "fichier"
    ext = ("." + name.rsplit(".", 1)[-1].lower()) if "." in name else ""
    vid_ext = {".mp4", ".webm", ".mov", ".m4v"}
    doc_ext = {".pdf", ".doc", ".docx", ".ppt", ".pptx", ".xls", ".xlsx", ".zip", ".txt"}
    if kind == "video":
        if ext not in vid_ext:
            bad("Format vidéo non autorisé. Utilisez MP4, WebM, MOV ou M4V.")
        max_mb = 300
    elif kind == "document":
        if ext not in doc_ext:
            bad("Format document non autorisé. Utilisez PDF, DOCX, PPTX, XLSX, ZIP ou TXT.")
        max_mb = 30
    else:
        bad("Type de fichier invalide.")
    exp = str(int(time.time()) + 600)
    msg = f"{kind}:{ext}:{exp}".encode("utf-8")
    sig = hmac.new(secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()
    q_params = urllib.parse.urlencode({"kind": kind, "name": name, "exp": exp, "sig": sig})
    return {"uploadUrl": f"{base}/upload?{q_params}", "expires": int(exp), "maxMb": max_mb}


# === IMGBB COVER UPLOAD ===
@route("POST", "/api/upload/imgbb", ("formateur", "admin"))
def api_upload_imgbb(ctx):
    import base64
    key = os.environ.get("IMGBB_API_KEY", "").strip()
    if not key:
        bad("IMGBB_API_KEY non configurée sur le serveur.", 400)
    raw_b64 = (ctx.body.get("image") or "").strip()
    if raw_b64.startswith("data:") and "," in raw_b64:
        raw_b64 = raw_b64.split(",", 1)[1].strip()
    if not raw_b64:
        bad("Aucune image reçue.")
    try:
        decoded = base64.b64decode(raw_b64, validate=True)
    except Exception:
        bad("Format d'image base64 invalide.")
    if len(decoded) <= 0 or len(decoded) > 1_450_000:
        bad("Image trop lourde (max 1,4 Mo). Compressez-la en WebP ou JPG.", 413)
    if not (
        decoded.startswith(b"\x89PNG\r\n\x1a\n")
        or decoded.startswith(b"\xff\xd8\xff")
        or decoded.startswith(b"GIF87a")
        or decoded.startswith(b"GIF89a")
        or (decoded.startswith(b"RIFF") and decoded[8:12] == b"WEBP")
    ):
        bad("Format d'image non supporté (JPG, PNG, GIF ou WebP uniquement).", 400)
    name = re.sub(r"[^a-zA-Z0-9_-]", "_", (ctx.s("name", "cover", 60).rsplit(".", 1)[0] or "cover"))[:40]
    payload = urllib.parse.urlencode({"key": key, "image": raw_b64, "name": name}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.imgbb.com/1/upload",
        data=payload,
        headers={"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError:
        bad("ImgBB a refusé l'envoi de l'image. Vérifiez IMGBB_API_KEY ou le format.", 502)
    except Exception:
        bad("Impossible de joindre ImgBB pour le moment. Réessayez.", 502)
    info = data.get("data") or {}
    url = info.get("url") or info.get("display_url") or ""
    if not data.get("success") or not url:
        bad("ImgBB n'a pas retourné d'URL d'image valide.", 502)
    return {"url": url, "thumb": (info.get("thumb") or {}).get("url", ""), "name": name}


# ---------------------------------------------------------------- API : administration
@route("GET", "/api/admin/stats", "admin")
def api_a_stats(ctx):
    e = earnings()
    days = []
    cutoff = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=13)).strftime("%Y-%m-%d")
    for r in q("SELECT substr(created_at,1,10) d, COUNT(*) n, COALESCE(SUM(amount),0) a FROM enrollments "
               "WHERE status='valide' AND created_at>=? GROUP BY d ORDER BY d", (cutoff,)):
        days.append(r)
    return {"users": {r["role"]: r["n"] for r in q("SELECT role,COUNT(*) n FROM users GROUP BY role")},
            "courses": {r["status"]: r["n"] for r in q("SELECT status,COUNT(*) n FROM courses GROUP BY status")},
            "enrollments": q1("SELECT COUNT(*) n FROM enrollments WHERE status='valide'")["n"],
            "gross": e["gross"], "platform": e["gross"] - e["net"], "instructors_share": e["net"],
            "pending_payments": q1("SELECT COUNT(*) n FROM enrollments WHERE status='en_attente'")["n"],
            "pending_courses": q1("SELECT COUNT(*) n FROM courses WHERE status='en_attente'")["n"],
            "pending_instructors": q1("SELECT COUNT(*) n FROM users WHERE role='formateur' AND status='en_attente'")["n"],
            "certificates": q1("SELECT COUNT(*) n FROM certificates")["n"], "days": days,
            "top": q(COURSE_SQL + " WHERE c.status='publie' ORDER BY students DESC LIMIT 5")}


@route("GET", "/api/admin/users", "admin")
def api_a_users(ctx):
    where, args = [], []
    if ctx.query.get("role"):
        where.append("role=?")
        args.append(ctx.query["role"])
    if ctx.query.get("status"):
        where.append("status=?")
        args.append(ctx.query["status"])
    if ctx.query.get("q"):
        where.append("(LOWER(name) LIKE LOWER(?) OR LOWER(email) LIKE LOWER(?))")
        args += [f"%{ctx.query['q']}%"] * 2
    sql = "SELECT id,name,email,phone,role,status,created_at FROM users" + (" WHERE " + " AND ".join(where) if where else "") + " ORDER BY id DESC LIMIT 300"
    return {"users": q(sql, args)}


@route("PUT", r"/api/admin/users/(\d+)", "admin")
def api_a_user_upd(ctx, uid):
    u = q1("SELECT * FROM users WHERE id=?", (int(uid),))
    if not u:
        bad("Utilisateur introuvable", 404)
    role, status = ctx.s("role", u["role"]), ctx.s("status", u["status"])
    name = ctx.s("name", u["name"], maxlen=100) or u["name"]
    email = (ctx.s("email", u["email"], maxlen=150) or u["email"]).lower()
    phone = ctx.s("phone", u["phone"] or "", maxlen=30)
    new_pw = ctx.s("password", "", maxlen=200)
    if role not in ("apprenant", "formateur", "admin") or status not in ("actif", "suspendu", "en_attente"):
        bad("Valeur invalide")
    if not EMAIL_RE.match(email):
        bad("Adresse e-mail invalide")
    if email != u["email"].lower() and q1("SELECT 1 FROM users WHERE LOWER(email)=LOWER(?) AND id<>?", (email, u["id"])):
        bad("Cette adresse e-mail est déjà utilisée", 409)
    if u["id"] == ctx.user["id"] and (role != "admin" or status != "actif"):
        bad("Vous ne pouvez pas modifier votre propre accès administrateur")
    if new_pw:
        if len(new_pw) < 6:
            bad("Le mot de passe doit contenir au moins 6 caractères")
        h, salt = hash_pw(new_pw)
        ex("UPDATE users SET name=?,email=?,phone=?,role=?,status=?,pw_hash=?,pw_salt=? WHERE id=?",
           (name, email, phone, role, status, h, salt, u["id"]))
    else:
        ex("UPDATE users SET name=?,email=?,phone=?,role=?,status=? WHERE id=?",
           (name, email, phone, role, status, u["id"]))
    if status == "suspendu":
        ex("DELETE FROM sessions WHERE user_id=?", (u["id"],))
    return {"ok": True}


@route("POST", "/api/admin/users", "admin")
def api_a_user_create(ctx):
    name, email, pw, role = ctx.s("name", maxlen=100), ctx.s("email", maxlen=150).lower(), ctx.s("password", maxlen=200), ctx.s("role", "apprenant")
    if len(name) < 3 or not EMAIL_RE.match(email) or len(pw) < 6 or role not in ("apprenant", "formateur", "admin"):
        bad("Vérifiez le nom, l'e-mail, le rôle et le mot de passe (6 caractères minimum)")
    if q1("SELECT 1 FROM users WHERE email=?", (email,)):
        bad("Cette adresse e-mail est déjà utilisée", 409)
    h, salt = hash_pw(pw)
    return {"id": ex("INSERT INTO users(name,email,phone,pw_hash,pw_salt,role,status,created_at) VALUES(?,?,?,?,?,?,'actif',?)",
                     (name, email, ctx.s("phone", maxlen=30), h, salt, role, now()))}


@route("GET", "/api/admin/courses", "admin")
def api_a_courses(ctx):
    where, args = "", ()
    if ctx.query.get("status"):
        where, args = " WHERE c.status=?", (ctx.query["status"],)
    return {"courses": q(COURSE_SQL + where + " ORDER BY CASE c.status WHEN 'en_attente' THEN 0 ELSE 1 END, c.id DESC LIMIT 300", args)}


@route("POST", r"/api/admin/courses/(\d+)/decision", "admin")
def api_a_course_decision(ctx, cid):
    c = get_course(int(cid))
    if not c:
        bad("Formation introuvable", 404)
    d = ctx.s("decision")
    if d == "publier":
        ex("UPDATE courses SET status='publie',review_note='' WHERE id=?", (c["id"],))
    elif d == "refuser":
        ex("UPDATE courses SET status='refuse',review_note=? WHERE id=?", (ctx.s("note", maxlen=500), c["id"]))
    elif d == "depublier":
        ex("UPDATE courses SET status='brouillon' WHERE id=?", (c["id"],))
    else:
        bad("Décision inconnue")
    return {"ok": True}


@route("GET", "/api/admin/payments", "admin")
def api_a_payments(ctx):
    conds, args = [], []
    if ctx.query.get("status"):
        conds.append("e.status=?")
        args.append(ctx.query["status"])
    qs = ctx.query.get("q", "").strip()
    if qs:
        conds.append("(LOWER(u.name) LIKE LOWER(?) OR LOWER(e.reference) LIKE LOWER(?) OR LOWER(c.title) LIKE LOWER(?))")
        args += [f"%{qs}%"] * 3
    where = (" WHERE " + " AND ".join(conds)) if conds else ""
    return {"payments": q("SELECT e.id,e.status,e.amount,e.method,e.reference,e.reject_reason,e.created_at,e.commission_pct,u.name AS learner,u.phone,"
                          "c.title,i.name AS instructor FROM enrollments e JOIN users u ON u.id=e.user_id JOIN courses c ON c.id=e.course_id "
                          "JOIN users i ON i.id=c.instructor_id" + where +
                          " ORDER BY CASE e.status WHEN 'en_attente' THEN 0 ELSE 1 END, e.id DESC LIMIT 300", args)}


@route("POST", r"/api/admin/payments/(\d+)/decision", "admin")
def api_a_pay_decision(ctx, eid):
    e = q1("SELECT * FROM enrollments WHERE id=?", (int(eid),))
    if not e:
        bad("Paiement introuvable", 404)
    d = ctx.s("decision")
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
    return {"ok": True}


@route("POST", "/api/admin/categories", "admin")
def api_a_cat_add(ctx):
    name = ctx.s("name", maxlen=60)
    if not name:
        bad("Donnez un nom à la catégorie")
    if q1("SELECT 1 FROM categories WHERE name=?", (name,)):
        bad("Cette catégorie existe déjà", 409)
    pos = q1("SELECT COALESCE(MAX(position),0)+1 n FROM categories")["n"]
    return {"id": ex("INSERT INTO categories(name,icon,position) VALUES(?,?,?)", (name, ctx.s("icon", "layers", 20) or "layers", pos))}


@route("PUT", r"/api/admin/categories/(\d+)", "admin")
def api_a_cat_upd(ctx, cid):
    name = ctx.s("name", maxlen=60)
    if not name:
        bad("Donnez un nom à la catégorie")
    ex("UPDATE categories SET name=?,icon=? WHERE id=?", (name, ctx.s("icon", "layers", 20) or "layers", int(cid)))
    return {"ok": True}


@route("DELETE", r"/api/admin/categories/(\d+)", "admin")
def api_a_cat_del(ctx, cid):
    if q1("SELECT 1 FROM courses WHERE category_id=?", (int(cid),)):
        bad("Impossible : des formations utilisent cette catégorie")
    ex("DELETE FROM categories WHERE id=?", (int(cid),))
    return {"ok": True}


@route("GET", "/api/admin/settings", "admin")
def api_a_settings(ctx):
    return {"settings": settings_all()}


@route("PUT", "/api/admin/settings", "admin")
def api_a_settings_upd(ctx):
    for k, v in (ctx.body.get("settings") or {}).items():
        if k not in DEFAULT_SETTINGS:
            continue
        v = str(v).strip()[:200]
        if k == "commission_pct":
            v = str(max(0, min(int(v or 0), 90)))
        if k == "new_badge_days":
            try:
                v = str(max(0, min(365, int(v or 0))))
            except ValueError:
                bad("Durée du badge Nouveau invalide (0 à 365 jours)")
        if k == "max_video_mb":
            v = str(max(1, min(int(v or 500), 5000)))
        ex("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (k, v))
    return {"ok": True}


@route("GET", "/api/admin/payouts", "admin")
def api_a_payouts(ctx):
    rows = q("SELECT id,name,email,phone FROM users WHERE role IN ('formateur','admin') AND "
             "(id IN (SELECT instructor_id FROM courses) OR id IN (SELECT instructor_id FROM payouts))")
    for r in rows:
        e = earnings(r["id"])
        r["gross"], r["net"] = e["gross"], e["net"]
        r["paid"] = q1("SELECT COALESCE(SUM(amount),0) n FROM payouts WHERE instructor_id=?", (r["id"],))["n"]
        r["balance"] = r["net"] - r["paid"]
    return {"instructors": rows,
            "history": q("SELECT p.id,p.amount,p.note,p.created_at,u.name FROM payouts p JOIN users u ON u.id=p.instructor_id ORDER BY p.id DESC LIMIT 50")}


@route("POST", "/api/admin/payouts", "admin")
def api_a_payout_add(ctx):
    iid, amount = ctx.i("instructor_id"), ctx.i("amount")
    if amount <= 0 or not q1("SELECT 1 FROM users WHERE id=?", (iid,)):
        bad("Montant ou formateur invalide")
    ex("INSERT INTO payouts(instructor_id,amount,note,created_at) VALUES(?,?,?,?)", (iid, amount, ctx.s("note", maxlen=200), now()))
    return {"ok": True}



# === BATCH 8 ADMIN CRUD ===
@route("DELETE", r"/api/admin/users/(\d+)", "admin")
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


@route("DELETE", r"/api/admin/courses/(\d+)", "admin")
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


@route("DELETE", r"/api/admin/payments/(\d+)", "admin")
def api_a_pay_del(ctx, eid):
    _audit(ctx, "suppression_paiement_bloquee", "enrollment", eid, "Tentative de suppression définitive bloquée")
    bad("La suppression définitive d'un paiement est interdite pour garantir la traçabilité comptable. Utilisez l'annulation avec motif.", 403)


@route("DELETE", r"/api/admin/payouts/(\d+)", "admin")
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


@route("DELETE", r"/api/admin/reviews/(\d+)/(\d+)", "admin")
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



# === BATCH 9 DISCUSSIONS & STAFF CHAT ===
@route("GET", r"/api/courses/(\d+)/discussions", "auth")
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


@route("POST", r"/api/courses/(\d+)/discussions", "auth")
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


@route("DELETE", r"/api/discussions/(\d+)", "auth")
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
        "SELECT u.id, u.name, u.email, u.status, u.avatar, "
        "(SELECT COUNT(*) FROM staff_messages m WHERE m.instructor_id=u.id) AS count, "
        "(SELECT MAX(m.created_at) FROM staff_messages m WHERE m.instructor_id=u.id) AS last_at, "
        "(SELECT m2.body FROM staff_messages m2 WHERE m2.instructor_id=u.id ORDER BY m2.id DESC LIMIT 1) AS last_body, "
        "(SELECT u2.role FROM staff_messages m3 JOIN users u2 ON u2.id=m3.sender_id WHERE m3.instructor_id=u.id ORDER BY m3.id DESC LIMIT 1) AS last_sender_role "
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


@route("DELETE", r"/api/staff/messages/(\d+)", ("formateur", "admin"))
def api_staff_msg_del(ctx, mid):
    m = q1("SELECT id, sender_id FROM staff_messages WHERE id=?", (int(mid),))
    if not m:
        bad("Message introuvable", 404)
    if ctx.user["role"] != "admin" and m["sender_id"] != ctx.user["id"]:
        bad("Accès refusé", 403)
    ex("DELETE FROM staff_messages WHERE id=?", (m["id"],))
    return {"ok": True}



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
    m = re.match(r"^/cours/(\d+)", clean_path)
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
    search = ctx.query.get("q", "").strip()
    days_raw = ctx.query.get("days", "").strip()
    conds, args = [], []
    if action:
        conds.append("action=?")
        args.append(action)
    if search:
        like = f"%{search}%"
        conds.append("(LOWER(actor_name) LIKE LOWER(?) OR LOWER(details) LIKE LOWER(?) OR LOWER(ip_mask) LIKE LOWER(?) OR LOWER(target_id) LIKE LOWER(?) OR LOWER(action) LIKE LOWER(?))")
        args.extend([like, like, like, like, like])
    if days_raw in ("1", "7", "30"):
        cutoff = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=int(days_raw) - 1)).strftime("%Y-%m-%d")
        conds.append("substr(created_at,1,10)>=?")
        args.append(cutoff)
    where = (" WHERE " + " AND ".join(conds)) if conds else ""
    rows = q(
        "SELECT id, actor_id, actor_name, action, target_type, target_id, details, ip_mask, ua_short, created_at "
        "FROM audit_logs" + where + " ORDER BY id DESC LIMIT 250",
        tuple(args),
    )
    today = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
    logins_today = q1("SELECT COUNT(*) AS n FROM audit_logs WHERE action='connexion' AND substr(created_at,1,10)=?", (today,))["n"]
    finance_count = q1("SELECT COUNT(*) AS n FROM audit_logs WHERE action IN ('paiement_valide','paiement_refuse','paiement_annule')")["n"]
    alerts_count = q1("SELECT COUNT(*) AS n FROM audit_logs WHERE action IN ('suppression_paiement_bloquee','session_revoquee','paiement_annule') OR details LIKE ?", ("%ERREUR%",))["n"]
    actions_list = [r["action"] for r in q("SELECT DISTINCT action FROM audit_logs ORDER BY action")]
    return {
        "logs": rows,
        "actions": actions_list,
        "kpis": {
            "logins_today": int(logins_today or 0),
            "finance_count": int(finance_count or 0),
            "alerts_count": int(alerts_count or 0),
        },
    }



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
        (sha(raw_token), user_id, int(time.time()) + 600, "", now()),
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
            f"<p style='color:#475569;font-size:14px'>Ce lien est valable <b>10 minutes</b> et à usage unique. Si vous n'êtes pas à l'origine de cette demande, ignorez simplement cet e-mail.</p>"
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


@route("POST", r"/api/admin/users/(\d+)/reset-link", "admin")
def api_a_user_reset_link(ctx, uid):
    uid = int(uid)
    u = q1("SELECT id, name, email FROM users WHERE id=?", (uid,))
    if not u:
        bad("Utilisateur introuvable", 404)
    link = _make_reset_link(ctx, uid)
    if "_audit" in globals():
        _audit(ctx, "reset_lien_admin", "user", uid, f"Lien de réinitialisation généré pour {u['email']}")
    return {"link": link, "email": u["email"], "name": u["name"]}


# ---------------------------------------------------------------- données de démonstration
CATEGORIES = [("Informatique & Numérique", "laptop"), ("Menuiserie & Bois", "square"), ("Couture & Mode", "scissors"),
              ("Cuisine & Restauration", "utensils"), ("Agriculture & Élevage", "sprout"), ("Entrepreneuriat & Gestion", "trend"),
              ("Électricité & Mécanique", "wrench"), ("Coiffure & Beauté", "sparkle"), ("Cordonnerie & Maroquinerie", "shoe"),
              ("Langues & Communication", "chat"), ("Marketing digital", "megaphone"), ("Art & Artisanat", "palette")]

DEMO = [
    dict(title="Initiation à l'informatique : bien démarrer", cat="Informatique & Numérique", price=0, level="debutant", color=0,
         subtitle="Comprendre l'ordinateur, Internet et l'e-mail, pas à pas et sans jargon.",
         description="Cette formation gratuite s'adresse à toute personne qui n'a jamais ou très peu utilisé un ordinateur. Vous apprendrez à reconnaître les éléments d'un ordinateur, à l'utiliser sans crainte, à naviguer sur Internet et à créer votre adresse e-mail.",
         objectives="Reconnaître les parties d'un ordinateur\nAllumer, utiliser et éteindre un ordinateur correctement\nNaviguer sur Internet en sécurité\nCréer et utiliser une adresse e-mail",
         sections=[("Découvrir l'ordinateur", [
             ("Les parties d'un ordinateur", 8, 1, "## Le matériel\nUn ordinateur est composé de plusieurs éléments qui travaillent ensemble.\n\n- **L'unité centrale** : le « cerveau » de la machine. Elle contient le processeur, la mémoire (RAM) et le disque de stockage.\n- **L'écran** : il affiche ce que fait l'ordinateur.\n- **Le clavier** : il sert à écrire du texte et des chiffres.\n- **La souris** : elle sert à déplacer le curseur et à cliquer.\n\n## À retenir\nSans électricité, rien ne fonctionne : pensez toujours à brancher votre ordinateur et, si possible, à utiliser un onduleur pour le protéger des coupures."),
             ("Allumer, utiliser et éteindre", 10, 0, "## Allumer\nAppuyez une fois sur le bouton de l'unité centrale (ou du portable). Attendez que le bureau s'affiche.\n\n## Utiliser\n- Un **clic gauche** sélectionne ou ouvre.\n- Un **clic droit** ouvre un menu d'options.\n- Un **double clic** ouvre un dossier ou un programme.\n\n## Éteindre correctement\nNe coupez jamais le courant directement. Cliquez sur **Démarrer**, puis **Arrêter**. Cela évite d'abîmer vos fichiers.")]),
             ("Internet et e-mail", [
             ("Naviguer sur Internet", 12, 0, "## Le navigateur\nPour aller sur Internet, on utilise un **navigateur** : Chrome, Firefox, Edge...\n\n## Faire une recherche\nTapez votre question dans la barre de recherche, par exemple « prix du ciment à Ouagadougou ». Lisez plusieurs résultats avant de vous faire une opinion.\n\n## Prudence\n- Ne donnez jamais votre mot de passe à quelqu'un.\n- Méfiez-vous des messages qui promettent de l'argent facile.\n- Vérifiez l'adresse du site avant de saisir des informations."),
             ("Créer et utiliser une adresse e-mail", 15, 0, "## Pourquoi une adresse e-mail ?\nElle sert à recevoir des messages, des documents, et à créer des comptes sur de nombreux services.\n\n## Créer un compte\n1. Ouvrez le site de votre fournisseur (par exemple Gmail).\n2. Cliquez sur **Créer un compte**.\n3. Choisissez une adresse simple, sans caractères compliqués.\n4. Choisissez un mot de passe long et notez-le dans un endroit sûr.\n\n## Envoyer un message\nCliquez sur **Écrire**, saisissez l'adresse du destinataire, un objet clair, votre message, puis **Envoyer**.")])],
         quiz=[("Quel élément est le « cerveau » de l'ordinateur ?", ["L'écran", "L'unité centrale", "Le clavier", "La souris"], 1, "L'unité centrale contient le processeur, la mémoire et le stockage."),
               ("Comment éteindre correctement un ordinateur ?", ["Débrancher le courant", "Fermer l'écran seulement", "Utiliser Démarrer puis Arrêter", "Appuyer sur toutes les touches"], 2, "Il faut toujours passer par le menu Démarrer pour protéger vos fichiers."),
               ("Que faire si un message promet de l'argent facile ?", ["Répondre vite", "Donner mon mot de passe", "Me méfier et ne pas cliquer", "Le transférer à tous mes amis"], 2, "Ce sont très souvent des arnaques.")]),
    dict(title="Menuiserie : fabriquer une table solide", cat="Menuiserie & Bois", price=15000, level="debutant", color=3,
         subtitle="Du choix du bois à la finition : réalisez votre première table en bois massif.",
         description="Apprenez les bases du métier de menuisier en fabriquant une table robuste. Vous verrez comment choisir le bois, utiliser les outils en sécurité, réaliser des assemblages solides et soigner la finition.",
         objectives="Choisir et préparer le bois\nUtiliser les outils de base en sécurité\nRéaliser des assemblages solides\nPoncer et vernir proprement",
         sections=[("Outils et matériaux", [
             ("Les outils indispensables", 10, 1, "## Mesurer et tracer\n- Mètre ruban, équerre, crayon de menuisier.\n\n## Couper et raboter\n- Scie à main ou scie circulaire, rabot, ciseau à bois.\n\n## Assembler\n- Marteau, maillet, serre-joints, perceuse, colle à bois.\n\n## Sécurité\nPortez toujours des lunettes de protection et ne travaillez jamais avec des vêtements flottants près d'une machine."),
             ("Bien choisir son bois", 12, 0, "## Les bois locaux\nAu Burkina, on trouve le **karité**, le **caïlcédrat (khaya)**, le **teck** ou le **melina** selon les régions et les budgets.\n\n## Critères de choix\n- Un bois **sec** ne se déforme pas.\n- Évitez les **nœuds** sur les pièces qui portent.\n- Vérifiez qu'il est **droit** en regardant le long de la planche.")]),
             ("Fabrication de la table", [
             ("Débit et préparation des pièces", 14, 0, "## Plan de coupe\nNotez toutes les dimensions avant de couper : plateau, 4 pieds, 4 traverses.\n\n## Règle d'or\n**Mesurez deux fois, coupez une fois.**\n\nRabotez ensuite chaque pièce pour obtenir des faces bien planes et des angles droits."),
             ("Assemblage et finition", 18, 0, "## Assemblage\nAssemblez d'abord les pieds avec les traverses (deux « cadres »), puis reliez les cadres. Contrôlez l'équerrage avant que la colle ne sèche.\n\n## Finition\n1. Poncez au papier grain 80, puis 120, puis 180.\n2. Dépoussiérez.\n3. Appliquez le vernis ou l'huile en couches fines.")])],
         quiz=[("Que faut-il faire avant de couper le bois ?", ["Couper directement", "Mesurer deux fois", "Chauffer le bois", "Mouiller le bois"], 1, "Mesurer deux fois évite de gaspiller du bois."),
               ("Quel bois est le mieux adapté pour éviter les déformations ?", ["Un bois humide", "Un bois sec", "Un bois plein de nœuds", "Un bois tordu"], 1, "Un bois sec est plus stable.")]),
    dict(title="Cuisine burkinabè : riz gras, tô et sauces", cat="Cuisine & Restauration", price=7500, level="debutant", color=5,
         subtitle="Maîtrisez les grands classiques de la cuisine burkinabè.",
         description="Que ce soit pour la maison ou pour vendre vos plats, cette formation vous apprend les recettes de base de la cuisine burkinabè avec des conseils d'hygiène, de dosage et de présentation.",
         objectives="Réussir le riz gras\nPréparer un tô et ses sauces\nRespecter les règles d'hygiène\nCalculer le coût d'un plat",
         sections=[("Les plats de base", [
             ("Le riz gras réussi", 15, 1, "## Ingrédients (6 personnes)\n- 1 kg de riz, 4 tomates, 2 oignons, 100 g de concentré de tomate, huile, ail, piment, cube, sel.\n\n## Étapes\n1. Faites revenir oignons et ail dans l'huile.\n2. Ajoutez les tomates et le concentré, laissez réduire.\n3. Versez l'eau, assaisonnez, portez à ébullition.\n4. Ajoutez le riz lavé et laissez cuire à feu doux, à couvert."),
             ("Le tô et la sauce gombo", 20, 0, "## Le tô\nDélayez la farine de mil ou de maïs dans de l'eau froide, versez dans l'eau bouillante et remuez vigoureusement jusqu'à obtenir une pâte lisse.\n\n## La sauce gombo\nCuisez les gombos coupés avec du poisson fumé, du soumbala, du piment et un peu de potasse pour un onctueux parfait.")]),
             ("Hygiène et rentabilité", [
             ("Règles d'hygiène", 9, 0, "## Les 5 règles\n- Se laver les mains avant et pendant la préparation.\n- Laver les légumes à l'eau propre.\n- Séparer cru et cuit.\n- Bien cuire la viande et le poisson.\n- Conserver les plats au frais et couverts."),
             ("Calculer le prix de revient", 11, 0, "## Méthode\n1. Additionnez le coût de tous les ingrédients utilisés.\n2. Ajoutez gaz/charbon et emballages.\n3. Divisez par le nombre de portions.\n4. Ajoutez votre marge (par exemple 30 %).\n\nCela vous évite de vendre à perte.")])],
         quiz=[]),
    dict(title="Entrepreneuriat : bien gérer son petit commerce", cat="Entrepreneuriat & Gestion", price=10000, level="intermediaire", color=2,
         subtitle="Tenir sa caisse, fixer ses prix et faire grandir son activité.",
         description="Vous avez une boutique, un atelier ou une idée de commerce ? Apprenez à suivre vos entrées et sorties d'argent, fixer vos prix, gérer votre stock et séparer vos dépenses personnelles de celles de l'entreprise.",
         objectives="Tenir un cahier de caisse\nFixer des prix rentables\nGérer son stock\nSéparer argent personnel et argent de l'activité",
         sections=[("Les bases de la gestion", [
             ("Le cahier de caisse", 10, 1, "## Pourquoi ?\nSans suivi, on ne sait jamais si l'on gagne ou si l'on perd de l'argent.\n\n## Comment faire\nChaque jour, notez dans deux colonnes :\n- **Entrées** : ce que vous encaissez.\n- **Sorties** : ce que vous dépensez.\n\nLe soir, calculez le solde et comparez-le à l'argent réellement en caisse."),
             ("Fixer ses prix", 12, 0, "## Formule simple\n**Prix de vente = Coût d'achat + frais + marge**\n\nExemple : un article acheté 1 000 FCFA, avec 100 FCFA de frais et une marge de 30 % sur 1 100 donne : 1 100 + 330 = **1 430 FCFA**, soit un prix arrondi à 1 450 FCFA."),
             ("Séparer argent personnel et professionnel", 8, 0, "## La règle\nFixez-vous un **salaire** chaque mois et ne prenez rien d'autre dans la caisse.\n\nCela protège votre activité et vous permet de voir son vrai résultat.")])],
         quiz=[]),
]


def seed():
    if q1("SELECT 1 FROM categories"):
        return
    for i, (n, ic) in enumerate(CATEGORIES, 1):
        ex("INSERT INTO categories(name,icon,position) VALUES(?,?,?)", (n, ic, i))
    for k, v in DEFAULT_SETTINGS.items():
        ex("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT DO NOTHING", (k, v))
    if os.environ.get("BAOBAB_SEED_DEMO", "0") != "1":
        return
    accounts = [("Administrateur Baobab", "admin@baobab.bf", secrets.token_urlsafe(18), "admin", "actif", ""),
                ("Aminata Ouédraogo", "formateur@baobab.bf", secrets.token_urlsafe(18), "formateur", "actif",
                 "Formatrice polyvalente à Ouagadougou, passionnée par la transmission des savoir-faire."),
                ("Issouf Traoré", "apprenant@baobab.bf", secrets.token_urlsafe(18), "apprenant", "actif", "")]
    ids = {}
    for name, email, pw, role, status, bio in accounts:
        h, salt = hash_pw(pw)
        ids[role] = ex("INSERT INTO users(name,email,pw_hash,pw_salt,role,status,bio,created_at) VALUES(?,?,?,?,?,?,?,?)",
                       (name, email, h, salt, role, status, bio, now()))
    print("Comptes de démonstration (mots de passe générés) :")
    for _, email, pw, _, _, _ in accounts:
        print(f"  {email} : {pw}")
    for d in DEMO:
        cat = q1("SELECT id FROM categories WHERE name=?", (d["cat"],))["id"]
        cid = ex("INSERT INTO courses(title,subtitle,description,objectives,category_id,instructor_id,price,level,cover_color,status,created_at,updated_at)"
                 " VALUES(?,?,?,?,?,?,?,?,?,'publie',?,?)",
                 (d["title"], d["subtitle"], d["description"], d["objectives"], cat, ids["formateur"], d["price"], d["level"], d["color"], now(), now()))
        for sp, (st, lessons) in enumerate(d["sections"], 1):
            sid = ex("INSERT INTO sections(course_id,title,position) VALUES(?,?,?)", (cid, st, sp))
            for lp, (lt, dur, prev, content) in enumerate(lessons, 1):
                ex("INSERT INTO lessons(section_id,title,type,content,duration,position,is_preview) VALUES(?,?,'texte',?,?,?,?)",
                   (sid, lt, content, dur, lp, prev))
        if d["quiz"]:
            qs = [{"q": a, "options": b, "answer": c, "explanation": e} for a, b, c, e in d["quiz"]]
            ex("INSERT INTO quizzes(course_id,pass_score,questions) VALUES(?,?,?)", (cid, 60, json.dumps(qs, ensure_ascii=False)))
    first = q1("SELECT id FROM courses ORDER BY id LIMIT 1")["id"]
    ex("INSERT INTO enrollments(user_id,course_id,status,amount,commission_pct,method,created_at) VALUES(?,?,'valide',0,20,'gratuit',?)",
       (ids["apprenant"], first, now()))
    ex("INSERT INTO reviews(user_id,course_id,rating,comment,created_at) VALUES(?,?,5,'Très clair, merci beaucoup pour cette formation !',?)",
       (ids["apprenant"], first, now()))


# ---------------------------------------------------------------- serveur HTTP
SEC_HEADERS = {"X-Content-Type-Options": "nosniff", "X-Frame-Options": "SAMEORIGIN", "Referrer-Policy": "same-origin"}


class Handler(BaseHTTPRequestHandler):
    server_version = "SavoirFasoAcademie/1.0"
    protocol_version = "HTTP/1.1"
    set_cookie = None
    extra_cookies = None

    def log_message(self, fmt, *args):
        if os.environ.get("BAOBAB_QUIET") != "1":
            sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    def get_cookie(self, name):
        raw = self.headers.get("Cookie")
        if not raw:
            return None
        c = SimpleCookie()
        try:
            c.load(raw)
        except Exception:
            return None
        return c[name].value if name in c else None

    def current_user(self):
        tok = self.get_cookie(COOKIE_NAME)
        if not tok:
            if COOKIE_NAME != "bs" and self.get_cookie("bs"):
                self.extra_cookies = [_cookie_str("", 0, "bs")]
            return None
        now_ts = int(time.time())
        th = sha(tok)
        r = q1("SELECT u.*, s.expires AS _sess_exp FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token=?", (th,))
        if not r or int(r["_sess_exp"]) <= now_ts or r["status"] == "suspendu":
            if r:
                ex("DELETE FROM sessions WHERE token=?", (th,))
            _clear_cookies_header(self)
            return None
        ttl = _session_ttl(r["role"])
        # Prolonge la session glissante (écrit en base au max 1x/minute pour économiser Aiven)
        if int(r["_sess_exp"]) - now_ts < ttl - 60:
            ex("UPDATE sessions SET expires=? WHERE token=?", (now_ts + ttl, th))
            self.set_cookie = _cookie_str(tok, ttl, COOKIE_NAME)
        r.pop("_sess_exp", None)
        return r

    def send_json(self, status, obj):
        def _json_default(v):
            if isinstance(v, decimal.Decimal):
                return float(v)
            if isinstance(v, (datetime.datetime, datetime.date)):
                return v.isoformat()
            raise TypeError(f"Object of type {type(v).__name__} is not JSON serializable")
        data = json.dumps(obj, ensure_ascii=False, default=_json_default).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        for k, v in SEC_HEADERS.items():
            self.send_header(k, v)
        if self.set_cookie:
            self.send_header("Set-Cookie", self.set_cookie)
        if self.extra_cookies:
            for _ck in self.extra_cookies:
                self.send_header("Set-Cookie", _ck)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def handle_any(self):
        parsed = urllib.parse.urlparse(self.path)
        path = urllib.parse.unquote(parsed.path)
        self.set_cookie = None
        try:
            if path.startswith("/api/"):
                return self.handle_api(path, parsed)
            if self.command not in ("GET", "HEAD"):
                return self.send_json(405, {"error": "Méthode non autorisée"})
            if path.startswith("/media/"):
                return self.handle_media(path[7:])
            return self.handle_static(path)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as e:  # noqa
            import traceback
            traceback.print_exc()
            try:
                self.send_json(500, {"error": "Erreur interne du serveur"})
            except Exception:
                pass

    do_GET = do_POST = do_PUT = do_DELETE = do_HEAD = handle_any

    def handle_api(self, path, parsed):
        method = "GET" if self.command == "HEAD" else self.command
        query = {k: v[0] for k, v in urllib.parse.parse_qs(parsed.query).items()}
        user = self.current_user()
        for m, rx, role, fn in ROUTES:
            if m != method:
                continue
            mt = rx.match(path)
            if not mt:
                continue
            try:
                if method != "GET" and self.headers.get("X-Requested-With") != "baobab":
                    bad("Requête refusée", 403)
                if not role_ok(user, role):
                    bad("Connexion requise" if not user else "Accès refusé", 401 if not user else 403)
                body = {}
                if method in ("POST", "PUT") and path != "/api/upload":
                    n = int(self.headers.get("Content-Length") or 0)
                    if n > 2_000_000:
                        bad("Requête trop volumineuse", 413)
                    raw = self.rfile.read(n) if n else b""
                    try:
                        body = json.loads(raw or b"{}")
                    except ValueError:
                        bad("Requête invalide")
                    if not isinstance(body, dict):
                        bad("Requête invalide")
                ctx = Ctx(self, user, body, query)
                out = fn(ctx, *mt.groups())
                return self.send_json(200, out)
            except ApiError as e:
                return self.send_json(e.status, {"error": e.msg})
        self.send_json(404, {"error": "Ressource introuvable"})

    def send_file(self, fpath, cacheable, download_name=None):
        size = os.path.getsize(fpath)
        ctype = mimetypes.guess_type(fpath)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript", "application/json", "image/svg+xml"):
            ctype += "; charset=utf-8"
        start, end, status = 0, size - 1, 200
        rng = self.headers.get("Range")
        if rng:
            m = re.match(r"bytes=(\d*)-(\d*)", rng)
            if m:
                a, b = m.groups()
                if a == "" and b:
                    start = max(0, size - int(b))
                elif a:
                    start = int(a)
                    if b:
                        end = min(int(b), size - 1)
                if start > end or start >= size:
                    self.send_response(416)
                    self.send_header("Content-Range", f"bytes */{size}")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                status = 206
        length = end - start + 1
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(length))
        if status == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Cache-Control", "public, max-age=3600" if cacheable else "no-cache")
        for k, v in SEC_HEADERS.items():
            self.send_header(k, v)
        if download_name:
            self.send_header("Content-Disposition", "inline; filename*=UTF-8''" + urllib.parse.quote(download_name))
        self.end_headers()
        if self.command == "HEAD":
            return
        with open(fpath, "rb") as f:
            f.seek(start)
            left = length
            while left > 0:
                chunk = f.read(min(1 << 18, left))
                if not chunk:
                    break
                self.wfile.write(chunk)
                left -= len(chunk)

    def handle_media(self, name):
        if not re.match(r"^(pub|lec)_[0-9a-f]{20}\.[a-z0-9]{2,5}$", name):
            return self.send_json(404, {"error": "Fichier introuvable"})
        if os.environ.get("SUPABASE_URL") and os.environ.get("SUPABASE_SERVICE_ROLE_KEY"):
            if not media_allowed(self.current_user(), name):
                return self.send_json(403, {"error": "Accès réservé aux inscrits"})
            bucket = urllib.parse.quote(os.environ.get("SUPABASE_STORAGE_BUCKET", "baobab-media"), safe="")
            url = signed_storage_url("object/sign/" + bucket + "/" + urllib.parse.quote(name, safe=""))
            self.send_response(302)
            self.send_header("Location", url)
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            return
        fpath = os.path.join(UPLOADS, name)
        if not os.path.isfile(fpath):
            return self.send_json(404, {"error": "Fichier introuvable"})
        if not media_allowed(self.current_user(), name):
            return self.send_json(403, {"error": "Accès réservé aux inscrits"})
        m = q1("SELECT original FROM media WHERE filename=?", (name,))
        self.send_file(fpath, name.startswith("pub_"), m["original"] if m else None)

    def handle_static(self, path):
        rel = path.lstrip("/") or "index.html"
        fpath = os.path.realpath(os.path.join(PUBLIC, rel))
        if not fpath.startswith(os.path.realpath(PUBLIC) + os.sep) or not os.path.isfile(fpath):
            fpath = os.path.join(PUBLIC, "index.html")  # SPA
            rel = "index.html"
        self.send_file(fpath, rel != "index.html" and not rel.endswith((".js", ".css")))


def initialize_database():
    if not os.environ.get("DATABASE_URL"):
        db().executescript(SCHEMA)
    seed()


def main():
    initialize_database()
    srv = ThreadingHTTPServer((HOST, PORT), Handler)
    srv.daemon_threads = True
    print(f"\n  Savoir Faso Académie démarrée sur http://localhost:{PORT}\n  Données : {DATA}\n  Ctrl+C pour arrêter\n")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nArrêt.")


if __name__ == "__main__":
    main()
