#!/usr/bin/env python3
"""Patch chirurgical Batch 10 (Sécurité — post-audit STRIX + revue white-box).
1. vercel.json : en-têtes HTTP de sécurité (X-Frame-Options, nosniff, Referrer-Policy, Permissions-Policy, HSTS, CSP).
2. server.py :
   - Validation stricte cover_url (https://, http:// ou / uniquement) dans clean_course_fields().
   - Vérification des magic bytes (PNG/JPEG/GIF/WebP) sur POST /api/upload/imgbb.
   - Cookie de déconnexion harmonisé (SameSite=Lax + Secure si SECURE_COOKIE).
3. public/app.js : helper safeUrl() appliqué à videoEmbed(), coverHTML() et modale document (+ rel="noopener noreferrer").
4. public/learn.js : safeUrl() sur les liens de documents de leçon (+ rel="noopener noreferrer").

Idempotent. Usage : python3 apply_batch10_security.py [--dry-run] [--root .]
"""
import argparse
import json
import pathlib


SEC_HEADERS = [
    {"key": "X-Frame-Options", "value": "DENY"},
    {"key": "X-Content-Type-Options", "value": "nosniff"},
    {"key": "Referrer-Policy", "value": "strict-origin-when-cross-origin"},
    {"key": "Permissions-Policy", "value": "camera=(), microphone=(), geolocation=()"},
    {"key": "Strict-Transport-Security", "value": "max-age=63072000; includeSubDomains"},
    {
        "key": "Content-Security-Policy",
        "value": (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline'; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: https:; "
            "font-src 'self' data:; "
            "connect-src 'self'; "
            "frame-src https://www.youtube-nocookie.com https://player.vimeo.com; "
            "frame-ancestors 'none'; "
            "base-uri 'self'; "
            "form-action 'self'"
        ),
    },
]


def replace_once_or_note(content, old, new, label, already_marker=None):
    if already_marker and already_marker in content:
        print(f"  [SKIP] {label} (déjà appliqué)")
        return content, False
    if old in content:
        print(f"  [OK]   {label}")
        return content.replace(old, new, 1), True
    print(f"  [WARN] {label} (motif introuvable — vérifie manuellement)")
    return content, False


def patch_vercel_json(root, dry_run):
    p = root / "vercel.json"
    if not p.exists():
        print("  [WARN] vercel.json introuvable — ignoré")
        return False
    data = json.loads(p.read_text(encoding="utf-8"))
    headers = data.get("headers") or []

    # Cherche une règle catch-all existante ("/(.*)" ou "/:path*")
    target = None
    for rule in headers:
        if rule.get("source") in ("/(.*)", "/:path*"):
            target = rule
            break

    changed = False
    if target is None:
        headers.append({"source": "/(.*)", "headers": list(SEC_HEADERS)})
        data["headers"] = headers
        changed = True
        print("  [OK]   vercel.json: ajout règle headers /(.*) avec CSP & sécurité")
    else:
        existing_keys = {h.get("key", "").lower(): h for h in target.get("headers", [])}
        added = 0
        for h in SEC_HEADERS:
            k = h["key"].lower()
            if k not in existing_keys:
                target.setdefault("headers", []).append(h)
                added += 1
            elif existing_keys[k].get("value") != h["value"]:
                existing_keys[k]["value"] = h["value"]
                added += 1
        if added:
            changed = True
            print(f"  [OK]   vercel.json: {added} en-tête(s) de sécurité ajouté(s)/mis à jour")
        else:
            print("  [SKIP] vercel.json: en-têtes de sécurité déjà à jour")

    if changed and not dry_run:
        p.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return changed


def patch_server_py(root, dry_run):
    p = root / "server.py"
    src = p.read_text(encoding="utf-8")
    changed = False

    # 1) Validation stricte de cover_url dans clean_course_fields()
    old_cover = """                cover_color=ctx.i("cover_color") % 8, cover_url=ctx.s("cover_url", maxlen=300))"""
    new_cover = """                cover_color=ctx.i("cover_color") % 8, cover_url=_safe_url(ctx.s("cover_url", maxlen=300)))"""
    src, c = replace_once_or_note(
        src,
        old_cover,
        new_cover,
        "server.py: validation _safe_url() sur cover_url",
        "_safe_url(",
    )
    if c:
        helper = '''def _safe_url(url):
    u = (url or "").strip()
    if not u:
        return ""
    if u.startswith("/") and not u.startswith("//"):
        return u
    low = u.lower()
    if low.startswith("https://") or low.startswith("http://"):
        return u
    return ""


'''
        anchor = "def clean_course_fields(ctx):"
        if anchor in src:
            src = src.replace(anchor, helper + anchor, 1)
            changed = True

    # 2) Vérification magic bytes sur POST /api/upload/imgbb
    old_b64 = """    if len(decoded) <= 0 or len(decoded) > 1_450_000:
        bad("Image trop lourde (max 1,4 Mo). Compressez-la en WebP ou JPG.", 413)"""
    new_b64 = """    if len(decoded) <= 0 or len(decoded) > 1_450_000:
        bad("Image trop lourde (max 1,4 Mo). Compressez-la en WebP ou JPG.", 413)
    if not (
        decoded.startswith(b"\\x89PNG\\r\\n\\x1a\\n")
        or decoded.startswith(b"\\xff\\xd8\\xff")
        or decoded.startswith(b"GIF87a")
        or decoded.startswith(b"GIF89a")
        or (decoded.startswith(b"RIFF") and decoded[8:12] == b"WEBP")
    ):
        bad("Format d'image non supporté (JPG, PNG, GIF ou WebP uniquement).", 400)"""
    src, c = replace_once_or_note(
        src,
        old_b64,
        new_b64,
        "server.py: vérification magic bytes sur /api/upload/imgbb",
        'b"\\x89PNG\\r\\n\\x1a\\n"',
    )
    changed = changed or c

    # 3) Cookie de déconnexion harmonisé (SameSite=Lax + Secure si SECURE_COOKIE)
    old_logout = '    ctx.h.set_cookie = "bs=; Path=/; HttpOnly; Max-Age=0"'
    new_logout = '    ctx.h.set_cookie = "bs=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0" + ("; Secure" if SECURE_COOKIE else "")'
    src, c = replace_once_or_note(
        src,
        old_logout,
        new_logout,
        "server.py: cookie logout SameSite=Lax + Secure",
        'bs=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0',
    )
    changed = changed or c

    if changed and not dry_run:
        p.write_text(src, encoding="utf-8")
    return changed


def patch_app_js(root, dry_run):
    p = root / "public" / "app.js"
    src = p.read_text(encoding="utf-8")
    changed = False

    # 1) Helper safeUrl(u)
    old_esc = "const esc = s => String(s ?? '').replace(/[&<>\"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '\"': '&quot;', \"'\": '&#39;' }[c]));"
    new_esc = old_esc + "\nconst safeUrl = u => { const s = String(u || '').trim(); return (s.startsWith('/') && !s.startsWith('//')) || /^https?:\\/\\//i.test(s) ? s : ''; };"
    src, c = replace_once_or_note(src, old_esc, new_esc, "app.js: ajout helper safeUrl()", "const safeUrl =")
    changed = changed or c

    # 2) videoEmbed fallback link
    old_vid = """  return `<div class="card pad"><p>Cette vidéo est hébergée sur un autre site.</p><a class="btn" href="${esc(url)}" target="_blank" rel="noopener">Ouvrir la vidéo ${ico('arrow-ur', 16)}</a></div>`;"""
    new_vid = """  const su = safeUrl(url);
  if (!su) return '<div class="empty"><p>Lien vidéo invalide.</p></div>';
  return `<div class="card pad"><p>Cette vidéo est hébergée sur un autre site.</p><a class="btn" href="${esc(su)}" target="_blank" rel="noopener noreferrer">Ouvrir la vidéo ${ico('arrow-ur', 16)}</a></div>`;"""
    src, c = replace_once_or_note(src, old_vid, new_vid, "app.js: safeUrl() dans videoEmbed()", "const su = safeUrl(url);")
    changed = changed or c

    # 3) coverHTML cover_url
    old_cov = """  if (c.cover_url) return `<span class="cover img" style="background-image:url('${esc(c.cover_url)}')">${chip}${lv}</span>`;"""
    new_cov = """  const cu = safeUrl(c.cover_url);
  if (cu) return `<span class="cover img" style="background-image:url('${esc(cu)}')">${chip}${lv}</span>`;"""
    src, c = replace_once_or_note(src, old_cov, new_cov, "app.js: safeUrl() dans coverHTML()", "const cu = safeUrl(c.cover_url);")
    changed = changed or c

    # 4) Aperçu modale document
    old_prev = """l.type === 'document' ? `<a class="btn" target="_blank" href="${esc(l.content)}">Ouvrir le document</a>`"""
    new_prev = """l.type === 'document' ? (safeUrl(l.content) ? `<a class="btn" target="_blank" rel="noopener noreferrer" href="${esc(safeUrl(l.content))}">Ouvrir le document</a>` : '<p class="muted">Lien de document invalide.</p>')"""
    src, c = replace_once_or_note(src, old_prev, new_prev, "app.js: safeUrl() + noopener noreferrer sur aperçu document", "safeUrl(l.content)")
    changed = changed or c

    if changed and not dry_run:
        p.write_text(src, encoding="utf-8")
    return changed


def patch_learn_js(root, dry_run):
    p = root / "public" / "learn.js"
    src = p.read_text(encoding="utf-8")
    changed = False

    old_doc = """${cur.content ? `<a class="btn" target="_blank" rel="noopener" href="${esc(cur.content)}">Ouvrir le document ${ico('arrow-ur', 16)}</a>` : '<p class="muted">Aucun fichier.</p>'}"""
    new_doc = """${safeUrl(cur.content) ? `<a class="btn" target="_blank" rel="noopener noreferrer" href="${esc(safeUrl(cur.content))}">Ouvrir le document ${ico('arrow-ur', 16)}</a>` : '<p class="muted">Aucun fichier valide.</p>'}"""
    src, c = replace_once_or_note(src, old_doc, new_doc, "learn.js: safeUrl() + noopener noreferrer sur document de leçon", "safeUrl(cur.content)")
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

    print(f"Application Batch 10 Sécurité sur {root} (dry_run={args.dry_run})")
    results = [
        patch_vercel_json(root, args.dry_run),
        patch_server_py(root, args.dry_run),
        patch_app_js(root, args.dry_run),
        patch_learn_js(root, args.dry_run),
    ]
    print(f"Terminé — {sum(results)} fichier(s) modifié(s).")


if __name__ == "__main__":
    main()
