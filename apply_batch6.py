#!/usr/bin/env python3
"""Patch chirurgical Batch 6 (durcissement DB & backend) pour Baobab Académie.
Sûr à exécuter plusieurs fois (idempotent).
Usage : python3 apply_batch6.py [--dry-run] [--root .]
"""
import argparse
import pathlib


SQL_MARKER = "-- === BATCH 6 INDEXES ==="
SQL_INDEX_BLOCK = """
-- === BATCH 6 INDEXES ===
CREATE INDEX IF NOT EXISTS i_courses_status_cat ON courses(status, category_id);
CREATE INDEX IF NOT EXISTS i_sessions_user ON sessions(user_id);
CREATE INDEX IF NOT EXISTS i_reviews_course ON reviews(course_id);
CREATE INDEX IF NOT EXISTS i_quiz_attempts_user_course ON quiz_attempts(user_id, course_id);
CREATE UNIQUE INDEX IF NOT EXISTS i_enr_ref_unique
  ON enrollments (UPPER(TRIM(reference)))
  WHERE reference IS NOT NULL AND TRIM(reference) <> '' AND status IN ('en_attente', 'valide');
"""


def replace_once_or_note(content, old, new, label, already_marker=None):
    if already_marker and already_marker in content:
        print(f"  [SKIP] {label} (déjà appliqué)")
        return content, False
    if old in content:
        print(f"  [OK]   {label}")
        return content.replace(old, new, 1), True
    print(f"  [WARN] {label} (motif introuvable — vérifie manuellement)")
    return content, False


def patch_server_py(root, dry_run):
    p = root / "server.py"
    src = p.read_text(encoding="utf-8")
    changed = False

    old_search = 'where.append("(c.title LIKE ? OR c.subtitle LIKE ? OR c.description LIKE ? OR u.name LIKE ?)")'
    new_search = 'where.append("(LOWER(c.title) LIKE LOWER(?) OR LOWER(c.subtitle) LIKE LOWER(?) OR LOWER(c.description) LIKE LOWER(?) OR LOWER(u.name) LIKE LOWER(?))")'
    src, c = replace_once_or_note(
        src,
        old_search,
        new_search,
        "server.py: recherche catalogue insensible à la casse (PG+SQLite)",
        "LOWER(c.title) LIKE LOWER(?)",
    )
    changed = changed or c

    old_ex = (
        "    cur = c.execute(_sql(sql), args)\n"
        '    row = cur.fetchone() if postgres and "RETURNING id" in sql.upper() else None\n'
        "    c.commit()\n"
        '    return row["id"] if row else (None if postgres else cur.lastrowid)'
    )
    new_ex = (
        "    try:\n"
        "        cur = c.execute(_sql(sql), args)\n"
        '        row = cur.fetchone() if postgres and "RETURNING id" in sql.upper() else None\n'
        "        c.commit()\n"
        "    except Exception:\n"
        "        try:\n"
        "            c.rollback()\n"
        "        except Exception:\n"
        "            pass\n"
        "        raise\n"
        '    return row["id"] if row else (None if postgres else cur.lastrowid)'
    )
    src, c = replace_once_or_note(
        src,
        old_ex,
        new_ex,
        "server.py: rollback explicite dans ex() en cas d'erreur SQL",
        "c.rollback()",
    )
    changed = changed or c

    if changed and not dry_run:
        p.write_text(src, encoding="utf-8")
    return changed


def patch_schema_sql(root, dry_run):
    p = root / "supabase" / "schema.sql"
    if not p.exists():
        print("  [WARN] supabase/schema.sql introuvable")
        return False
    src = p.read_text(encoding="utf-8")
    if SQL_MARKER in src:
        print("  [SKIP] supabase/schema.sql: index Batch 6 déjà présents")
        return False
    src = src.rstrip() + "\n" + SQL_INDEX_BLOCK
    print("  [OK]   supabase/schema.sql: ajout 4 index de perf + index unique partiel Mobile Money")
    if not dry_run:
        p.write_text(src, encoding="utf-8")
    return True


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--root", default=".")
    args = parser.parse_args()
    root = pathlib.Path(args.root).resolve()

    print(f"Application Batch 6 sur {root} (dry_run={args.dry_run})")
    results = [
        patch_server_py(root, args.dry_run),
        patch_schema_sql(root, args.dry_run),
    ]
    print(f"Terminé — {sum(results)} fichier(s) modifié(s).")


if __name__ == "__main__":
    main()
