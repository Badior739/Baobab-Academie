-- Migration Aiven PostgreSQL — Batch 12 : Audit logs + Sessions tracées (Batch 12 Admin Pro)
BEGIN;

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

COMMIT;
