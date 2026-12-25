#!/usr/bin/env python3
"""Patch chirurgical Batch 5 (P1/P2) pour Baobab Académie.
Sûr à exécuter plusieurs fois (idempotent). Ne touche pas à STATIC_CONFIG/S.dataStatus.
Usage : python3 apply_batch5.py [--dry-run]
"""
import argparse
import pathlib
import sys


def replace_once_or_note(content, old, new, label, already_marker=None):
    if already_marker and already_marker in content:
        print(f"  [SKIP] {label} (déjà appliqué)")
        return content, False
    if old in content:
        print(f"  [OK]   {label}")
        return content.replace(old, new, 1), True
    print(f"  [WARN] {label} (motif introuvable — vérifie manuellement)")
    return content, False


def patch_dash_js(root, dry_run):
    p = root / "public" / "dash.js"
    src = p.read_text(encoding="utf-8")
    changed = False

    old_badges = (
        "async function adminBadges() {\n"
        "  try { const s = await api('/admin/stats'); return { s, b: { courses: s.pending_courses, payments: s.pending_payments, instructors: s.pending_instructors } }; } catch (e) { return { s: null, b: {} }; }\n"
        "}"
    )
    new_badges = (
        "async function adminBadges() {\n"
        "  try { const s = await api('/admin/stats'); return { s, b: { courses: s.pending_courses, payments: s.pending_payments, instructors: s.pending_instructors }, error: null }; }\n"
        "  catch (e) { return { s: null, b: {}, error: (e && e.message) ? e.message : 'Erreur lors du chargement des statistiques.' }; }\n"
        "}"
    )
    src, c = replace_once_or_note(src, old_badges, new_badges, "dash.js: adminBadges() conserve le message d'erreur", "error: (e && e.message)")
    changed = changed or c

    old_admin = (
        "  const { s, b } = await adminBadges();\n"
        "  const max = Math.max(1, ...s.days.map(d => d.n));"
    )
    new_admin = (
        "  const { s, b, error } = await adminBadges();\n"
        "  if (!s) {\n"
        "    dashLayout('admin', '', `<h1>Tableau de bord</h1><div class=\"err\"><b>Impossible de charger l'administration.</b> ${esc(error || 'Erreur serveur.')}</div><button class=\"btn mt\" onclick=\"route()\">Réessayer</button>`, b);\n"
        "    return;\n"
        "  }\n"
        "  const max = Math.max(1, ...s.days.map(d => d.n));"
    )
    src, c = replace_once_or_note(src, old_admin, new_admin, "dash.js: #/admin gère s === null proprement", "Impossible de charger l'administration.")
    changed = changed or c

    if changed and not dry_run:
        p.write_text(src, encoding="utf-8")
    return changed


def patch_server_py(root, dry_run):
    p = root / "server.py"
    src = p.read_text(encoding="utf-8")
    old = 'where.append("(name LIKE ? OR email LIKE ?)")'
    new = 'where.append("(LOWER(name) LIKE LOWER(?) OR LOWER(email) LIKE LOWER(?))")'
    src, changed = replace_once_or_note(src, old, new, "server.py: recherche utilisateurs insensible à la casse (PG+SQLite)", "LOWER(name) LIKE LOWER(?)")
    if changed and not dry_run:
        p.write_text(src, encoding="utf-8")
    return changed


def patch_app_js(root, dry_run):
    p = root / "public" / "app.js"
    src = p.read_text(encoding="utf-8")
    old = '<p class="mt" style="max-width:330px">La plateforme burkinabè de formation en ligne : apprenez un métier avec des professionnels, à votre rythme.</p></div>'
    new = (
        '<p class="mt" style="max-width:330px">La plateforme burkinabè de formation en ligne : apprenez un métier avec des professionnels, à votre rythme.</p>'
        '<p class="small" style="margin-top:10px;opacity:.88">Paiements : Orange Money · Moov Money · Wave</p></div>'
    )
    src, changed = replace_once_or_note(src, old, new, "app.js: moyens de paiement ajoutés dans le pied de page", "Paiements : Orange Money · Moov Money · Wave")
    if changed and not dry_run:
        p.write_text(src, encoding="utf-8")
    return changed


CSS_MARKER = "/* === BATCH 5 P1/P2 POLISH === */"
CSS_BLOCK = """
/* === BATCH 5 P1/P2 POLISH === */
/* Cartes de formation : éviter que 5 000 FCFA touche le bord droit */
.cc-foot{display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px 12px;white-space:normal}
.cc-foot .price{font-size:1.05rem;margin-left:auto;white-space:nowrap}

/* Catalogue : afficher toutes les catégories sans tronquer Agriculture */
.fbar .wrap{align-items:flex-start;gap:14px}
.fbar .chips{flex-wrap:wrap;overflow:visible;row-gap:8px;padding:2px 0}
@media(max-width:640px){
  .fbar .wrap{flex-direction:column;align-items:stretch}
  .fbar .chips{flex-wrap:nowrap;overflow-x:auto;padding-bottom:6px;-webkit-mask-image:linear-gradient(90deg,#000 88%,transparent);mask-image:linear-gradient(90deg,#000 88%,transparent)}
}

/* Fiche formation : plus d'air sous 'Ce que vous allez apprendre' */
.objs{margin-bottom:20px}
.cb{padding:34px 0 24px}

/* Frise zigzag : toujours 100% largeur */
.weave,.weave i{width:100%;max-width:none;display:block}

/* Cartes de domaine : meilleur contraste du texte blanc */
.tile::after{content:"";position:absolute;inset:0;background:linear-gradient(180deg,rgba(10,42,32,.18) 0%,rgba(10,42,32,.66) 100%);pointer-events:none;z-index:0}
.tile b,.tile .cnt,.tile .ic,.tile .go{position:relative;z-index:1}
"""


def patch_style_css(root, dry_run):
    p = root / "public" / "style.css"
    src = p.read_text(encoding="utf-8")
    if CSS_MARKER in src:
        print("  [SKIP] style.css: bloc Batch 5 déjà présent")
        return False
    src = src.rstrip() + "\n" + CSS_BLOCK
    print("  [OK]   style.css: ajout bloc polish P1/P2 (cartes, catalogue, fiche cours, zigzag, contraste)")
    if not dry_run:
        p.write_text(src, encoding="utf-8")
    return True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--root", default=".")
    args = parser.parse_args()
    root = pathlib.Path(args.root).resolve()

    print(f"Application Batch 5 sur {root} (dry_run={args.dry_run})")
    results = [
        patch_dash_js(root, args.dry_run),
        patch_server_py(root, args.dry_run),
        patch_app_js(root, args.dry_run),
        patch_style_css(root, args.dry_run),
    ]
    print(f"Terminé — {sum(results)} fichier(s) modifié(s).")


if __name__ == "__main__":
    main()
