#!/usr/bin/env python3
"""Renommage propre de la marque visible : Baobab Académie -> Savoir Faso Académie.
Ne touche PAS aux en-têtes internes (X-Requested-With), cookies, chemins DB ni certificats existants.
Idempotent. Usage : python3 apply_rebrand_sfa.py [--dry-run] [--root .]
"""
import argparse
import pathlib

OLD = "Baobab Académie"
NEW = "Savoir Faso Académie"

TARGETS = [
    ("public/index.html", [("Baobab Académie", NEW)]),
    ("public/app.js", [
        ("Baobab Académie", NEW),
        ("BAOBAB ACADÉMIE", "SAVOIR FASO ACADÉMIE"),
        ("Formateur praticien sur Baobab Académie.", "Formateur praticien sur Savoir Faso Académie."),
    ]),
    ("public/learn.js", [
        ("Baobab Académie", NEW),
        ("BAOBAB ACADÉMIE", "SAVOIR FASO ACADÉMIE"),
    ]),
    ("public/dash.js", [
        ("Baobab Académie", NEW),
        ("BAOBAB ACADÉMIE", "SAVOIR FASO ACADÉMIE"),
    ]),
    ("server.py", [
        ('"platform_name": "Baobab Académie"', f'"platform_name": "{NEW}"'),
        ("Baobab Académie — plateforme", f"{NEW} — plateforme"),
        ("Baobab Académie démarrée", f"{NEW} démarrée"),
        ('server_version = "BaobabAcademie/1.0"', 'server_version = "SavoirFasoAcademie/1.0"'),
    ]),
    ("supabase/schema.sql", [
        ("('platform_name', 'Baobab Académie')", f"('platform_name', '{NEW}')"),
    ]),
]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--root", default=".")
    args = parser.parse_args()
    root = pathlib.Path(args.root).resolve()

    print(f"Renommage vers '{NEW}' sur {root} (dry_run={args.dry_run})")
    total = 0
    for rel, pairs in TARGETS:
        p = root / rel
        if not p.exists():
            continue
        src = p.read_text(encoding="utf-8")
        new_src = src
        file_hits = 0
        for old, new in pairs:
            c = new_src.count(old)
            if c:
                new_src = new_src.replace(old, new)
                file_hits += c
        if file_hits:
            print(f"  [OK]   {rel} ({file_hits} remplacement(s))")
            total += 1
            if not args.dry_run:
                p.write_text(new_src, encoding="utf-8")
        else:
            print(f"  [SKIP] {rel} (aucune occurrence restante)")
    print(f"Terminé — {total} fichier(s) modifié(s).")


if __name__ == "__main__":
    main()
