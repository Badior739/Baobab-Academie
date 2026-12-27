-- Migration Aiven PostgreSQL — Batch 13 : Réinitialisation de mot de passe (Brevo API)
BEGIN;

CREATE TABLE IF NOT EXISTS password_resets (
  token_hash TEXT PRIMARY KEY,
  user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  expires BIGINT NOT NULL,
  used_at TEXT DEFAULT '',
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS i_pr_user ON password_resets(user_id);

COMMIT;
