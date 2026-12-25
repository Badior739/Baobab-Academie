#!/usr/bin/env bash
set -euo pipefail

# Sauvegarde quotidienne de la base Aiven PostgreSQL (Baobab Académie)
# Ne contient aucun secret : lit ~/.config/baobab/backup.env (chmod 600)

ENV_FILE="${BAOBAB_BACKUP_ENV:-$HOME/.config/baobab/backup.env}"
if [[ ! -f "$ENV_FILE" ]]; then
  echo "[ERREUR] Fichier de configuration introuvable : $ENV_FILE" >&2
  exit 1
fi

# shellcheck disable=SC1090
source "$ENV_FILE"

: "${DATABASE_URL:?DATABASE_URL doit être défini dans $ENV_FILE}"
BACKUP_DIR="${BACKUP_DIR:-$HOME/backups/baobab}"
RETENTION_DAYS="${RETENTION_DAYS:-14}"
LOG_FILE="${BACKUP_DIR}/backup.log"

mkdir -p "$BACKUP_DIR"
chmod 700 "$BACKUP_DIR"

if ! command -v pg_dump >/dev/null 2>&1; then
  echo "[$(date -u '+%Y-%m-%d %H:%M:%S UTC')] [ERREUR] pg_dump introuvable. Installe postgresql-client." | tee -a "$LOG_FILE" >&2
  exit 1
fi

TIMESTAMP="$(date -u '+%Y%m%d_%H%M%S')"
OUT_FILE="${BACKUP_DIR}/baobab_aiven_${TIMESTAMP}.sql.gz"
TMP_FILE="${OUT_FILE}.tmp"

echo "[$(date -u '+%Y-%m-%d %H:%M:%S UTC')] Début backup -> ${OUT_FILE}" >> "$LOG_FILE"

# Dump compressé (sans afficher DATABASE_URL dans les logs)
pg_dump "$DATABASE_URL" \
  --no-owner \
  --no-privileges \
  --clean \
  --if-exists \
  | gzip -9 > "$TMP_FILE"

# Contrôle d'intégrité gzip + taille minimale (> 1 Ko)
if ! gzip -t "$TMP_FILE"; then
  rm -f "$TMP_FILE"
  echo "[$(date -u '+%Y-%m-%d %H:%M:%S UTC')] [ERREUR] Archive gzip corrompue" | tee -a "$LOG_FILE" >&2
  exit 1
fi

FILE_SIZE="$(wc -c < "$TMP_FILE" | tr -d ' ')"
if [[ "$FILE_SIZE" -lt 1024 ]]; then
  rm -f "$TMP_FILE"
  echo "[$(date -u '+%Y-%m-%d %H:%M:%S UTC')] [ERREUR] Backup trop petit (${FILE_SIZE} octets)" | tee -a "$LOG_FILE" >&2
  exit 1
fi

mv "$TMP_FILE" "$OUT_FILE"
chmod 600 "$OUT_FILE"

# Rotation : supprime les backups plus vieux que RETENTION_DAYS
find "$BACKUP_DIR" -maxdepth 1 -name 'baobab_aiven_*.sql.gz' -type f -mtime +"$RETENTION_DAYS" -delete

# Copie hors VPS optionnelle vers Cloudflare R2 (si rclone est configuré avec un remote)
if [[ -n "${RCLONE_REMOTE:-}" ]] && command -v rclone >/dev/null 2>&1; then
  rclone copy "$OUT_FILE" "$RCLONE_REMOTE" --quiet
  echo "[$(date -u '+%Y-%m-%d %H:%M:%S UTC')] Copie distante OK -> ${RCLONE_REMOTE}" >> "$LOG_FILE"
fi

echo "[$(date -u '+%Y-%m-%d %H:%M:%S UTC')] Backup OK (${FILE_SIZE} octets) -> ${OUT_FILE}" >> "$LOG_FILE"
echo "OK: ${OUT_FILE} (${FILE_SIZE} octets)"
