#!/usr/bin/env bash
set -euo pipefail

# Vérifie l'intégrité du dernier backup Baobab Académie (sans modifier la prod)

BACKUP_DIR="${BACKUP_DIR:-$HOME/backups/baobab}"
TARGET="${1:-$(ls -1t "${BACKUP_DIR}"/baobab_aiven_*.sql.gz 2>/dev/null | head -n 1 || true)}"

if [[ -z "$TARGET" || ! -f "$TARGET" ]]; then
  echo "[ERREUR] Aucun fichier backup trouvé dans ${BACKUP_DIR}" >&2
  exit 1
fi

echo "Vérification : $TARGET"
SIZE="$(wc -c < "$TARGET" | tr -d ' ')"
echo "Taille compressée : ${SIZE} octets"

gzip -t "$TARGET"
echo "Archive gzip : OK"

TABLES="$(zgrep -c '^CREATE TABLE ' "$TARGET" || true)"
INSERTS="$(zgrep -cE '^(INSERT INTO |COPY )' "$TARGET" || true)"
echo "Tables CREATE TABLE détectées : ${TABLES}"
echo "Blocs de données (INSERT/COPY) : ${INSERTS}"

if [[ "$TABLES" -lt 10 ]]; then
  echo "[ATTENTION] Moins de 10 tables trouvées — vérifie que la base dumpée est bien Baobab Académie." >&2
  exit 1
fi

echo "CONTRÔLE D'INTÉGRITÉ : OK"
